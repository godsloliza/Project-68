"""งานและ test case

- ผู้รับผิดชอบวิชาและ admin แก้ไขงานและ test case
- ผู้สอนกำหนดเวลาให้เฉพาะกลุ่มของตน และเห็น test case ที่ซ่อนของวิชาที่สอน
- นักศึกษาเห็นงานเมื่อเผยแพร่แล้วและถึงเวลาเปิดของกลุ่มตน
"""
from datetime import datetime
from typing import Any

from sqlalchemy import Select, and_, case, delete, exists, false, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Assignment,
    BaseFile,
    Course,
    Enrollment,
    ExecutionJob,
    Grade,
    Notification,
    ReferenceFile,
    ReportExport,
    RubricPreview,
    Schedule,
    Section,
    Submission,
    TestCase,
    TrialRun,
    User,
)
from app.schemas.assignment import (
    AssignmentIn,
    AssignmentOut,
    ScheduleIn,
    ScheduleOut,
    TestCaseIn,
    TestCaseOut,
)
from app.schemas.common import PageParams
from app.services import audit, storage
from app.services.audit import Action
from app.services.courses import (
    Forbidden,
    NotFound,
    Rejected,
    can_edit_course,
    get_course,
    visible_courses,
    visible_sections,
)

MAX_TEST_CASES = 200
AFFECTS_SCORE = {"max_score", "time_limit_ms", "memory_limit_mb"}


def server_time(db: Session) -> datetime:
    """เวลาจริงของฐานข้อมูล ไม่ใช่เวลาที่ transaction เริ่ม"""
    return db.scalar(select(func.clock_timestamp()))


def phase(assignment: Assignment, schedule: Schedule, now: datetime) -> str:
    if now < schedule.opens_at:
        return "upcoming"
    if assignment.status != "published":
        return "ended"
    if schedule.due_at is None or now <= schedule.due_at:
        return "open"
    return "late" if schedule.late_until and now <= schedule.late_until else "ended"


# ---------- สิทธิ์ ----------

def _student_schedules(user: User) -> Select[Any]:
    """งานที่นักศึกษาเห็นได้ พร้อมเวลาของกลุ่มที่เรียน"""
    return (
        select(Assignment, Schedule)
        .join(Schedule, Schedule.assignment_id == Assignment.id)
        .join(Enrollment, Enrollment.section_id == Schedule.section_id)
        .where(
            Enrollment.user_id == user.id,
            Assignment.status != "draft",
            Schedule.opens_at <= func.now(),
        )
    )


def get_for_student(db: Session, user: User, assignment_id: int) -> tuple[Assignment, Schedule]:
    row = db.execute(
        _student_schedules(user).where(Assignment.id == assignment_id)
    ).one_or_none()
    if row is None:
        # ตอบเหมือนกันทั้งงานที่ไม่มีอยู่ ฉบับร่าง และงานที่ยังไม่เปิด
        raise NotFound
    return row[0], row[1]


def get_assignment(
    db: Session, user: User, assignment_id: int, *, manage: bool = False
) -> Assignment:
    """ทุก endpoint ของงานต้องผ่านฟังก์ชันนี้หรือ get_for_student"""
    if user.role == "student":
        if manage:
            raise Forbidden
        return get_for_student(db, user, assignment_id)[0]
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise NotFound
    get_course(db, user, assignment.course_id, manage=manage)
    if assignment.status == "draft" and not can_edit_course(user, assignment.course):
        raise NotFound
    return assignment


# ---------- รายการ ----------

def _filtered(
    db: Session, user: User, search: str, course_id: int | None, state: str | None,
) -> Select[Any]:
    if user.role == "student":
        stmt = _student_schedules(user)
    else:
        courses = visible_courses(user).order_by(None).with_only_columns(Course.id)
        stmt = select(Assignment).where(Assignment.course_id.in_(courses))
        if user.role == "teacher":
            stmt = stmt.join(Assignment.course).where(
                or_(Assignment.status != "draft", Course.teacher_id == user.id))
    if word := search.strip():
        stmt = stmt.where(Assignment.title.icontains(word, autoescape=True))
    if course_id:
        stmt = stmt.where(Assignment.course_id == course_id)
    if user.role == "student":
        stmt = _student_state(stmt, user, state)
    elif state in ("draft", "published", "closed"):
        stmt = stmt.where(Assignment.status == state)
    elif state:
        stmt = stmt.where(false())
    return stmt


def _count(db: Session, stmt: Select[Any]) -> int:
    return db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0


def count_by_state(
    db: Session, user: User, *, search: str = "", course_id: int | None = None,
) -> dict[str, int]:
    """จำนวนในแต่ละแท็บของหน้างาน ใช้เงื่อนไขเดียวกับรายการ"""
    states = (("todo", "submitted", "missed") if user.role == "student"
              else ("published", "draft", "closed"))
    return {"all": _count(db, _filtered(db, user, search, course_id, None))} | {
        state: _count(db, _filtered(db, user, search, course_id, state)) for state in states}


def list_assignments(
    db: Session, user: User, page: PageParams, *, search: str = "",
    course_id: int | None = None, state: str | None = None, sort: str | None = None,
) -> tuple[list[AssignmentOut], int]:
    stmt = _filtered(db, user, search, course_id, state)
    total = _count(db, stmt)
    if user.role == "student":
        accepting = _accepting()
        orders = {
            "title": (Assignment.title,),
            "due": (Schedule.due_at.asc().nulls_last(),),
        }.get(sort or "", (
            # งานที่ยังส่งได้มาก่อน เรียงตามกำหนดส่ง แล้วตามด้วยงานที่จบล่าสุด
            case((accepting, 0), else_=1),
            case((accepting, Schedule.due_at)).asc().nulls_last(),
            Schedule.due_at.desc().nulls_last(),
        ))
    else:
        orders = (Assignment.title,) if sort == "title" else ()
    rows = db.execute(
        stmt.options(joinedload(Assignment.course))
        .order_by(*orders, Assignment.id.desc()).limit(page.limit).offset(page.offset)
    ).all()
    if user.role == "student":
        return _student_items(db, user, [(row[0], row[1]) for row in rows]), total
    return _staff_items(db, user, [row[0] for row in rows]), total


def _accepting():
    return and_(
        Assignment.status == "published",
        or_(
            Schedule.due_at.is_(None), Schedule.due_at >= func.now(),
            Schedule.late_until >= func.now(),
        ),
    )


def _student_state(stmt: Select[Any], user: User, state: str | None) -> Select[Any]:
    submitted = exists().where(
        Submission.assignment_id == Assignment.id, Submission.user_id == user.id)
    conditions = {
        "todo": (_accepting(), ~submitted),
        "submitted": (submitted,),
        "missed": (~func.coalesce(_accepting(), False), ~submitted),
    }
    if state and state not in conditions:
        return stmt.where(false())
    return stmt.where(*conditions[state]) if state else stmt


def out(db: Session, user: User, assignment_id: int) -> AssignmentOut:
    if user.role == "student":
        return _student_items(db, user, [get_for_student(db, user, assignment_id)])[0]
    return _staff_items(db, user, [get_assignment(db, user, assignment_id)])[0]


def _base(user: User, assignment: Assignment) -> dict[str, Any]:
    columns = (
        "id", "course_id", "title", "description", "allowed_languages", "status", "max_score",
        "late_penalty_percent", "max_attempts", "time_limit_ms", "memory_limit_mb",
        "ai_policy",
    )
    return {name: getattr(assignment, name) for name in columns} | {
        "course_code": assignment.course.code, "course_name": assignment.course.name,
        "can_edit": can_edit_course(user, assignment.course),
        "rubric": _rubric(user, assignment),
    }


def _rubric(user: User, assignment: Assignment) -> dict[str, Any] | None:
    if assignment.rubric is None:
        return None
    hidden = sum(item["hidden"] for item in assignment.rubric["elements"])
    shown = [item for item in assignment.rubric["elements"]
             if user.role != "student" or not item["hidden"]]
    return assignment.rubric | {"elements": shown, "hidden_elements": hidden}


def _student_items(
    db: Session, user: User, rows: list[tuple[Assignment, Schedule]]
) -> list[AssignmentOut]:
    now = server_time(db)
    sent = {
        row.assignment_id: row
        for row in db.execute(
            select(Submission.assignment_id, Submission.attempt, Submission.submitted_at,
                   Submission.id, Submission.status,
                   func.coalesce(Grade.override_score, Grade.auto_score).label("score"))
            .outerjoin(Grade, Grade.submission_id == Submission.id)
            .where(Submission.user_id == user.id,
                   Submission.assignment_id.in_([a.id for a, _ in rows]))
            .ext(distinct_on(Submission.assignment_id))
            .order_by(Submission.assignment_id, Submission.attempt.desc())
        )
    }
    items = []
    for assignment, schedule in rows:
        last = sent.get(assignment.id)
        items.append(AssignmentOut(
            **_base(user, assignment), opens_at=schedule.opens_at, due_at=schedule.due_at,
            late_until=schedule.late_until, phase=phase(assignment, schedule, now),
            attempts=last.attempt if last else 0,
            last_submitted_at=last and last.submitted_at, last_submission_id=last and last.id,
            last_status=last and last.status, score=last and last.score,
        ))
    return items


def _staff_items(db: Session, user: User, rows: list[Assignment]) -> list[AssignmentOut]:
    items = []
    summaries = _section_summaries(db, user, rows)
    for assignment in rows:
        sections = summaries.get(assignment.id, [])
        dated = [s for s in sections if s.opens_at]
        due = [s.due_at for s in dated if s.due_at]
        items.append(AssignmentOut(
            **_base(user, assignment),
            opens_at=min((s.opens_at for s in dated), default=None),
            due_at=max(due, default=None),
            student_count=sum(s.student_count for s in dated),
            submitted_count=sum(s.submitted_count for s in dated),
            unscheduled_sections=len(sections) - len(dated),
        ))
    return items


def _section_summaries(
    db: Session, user: User, assignments: list[Assignment]
) -> dict[int, list[ScheduleOut]]:
    """ทุกกลุ่มที่ผู้ใช้ดูแลในวิชาของแต่ละงาน พร้อมเวลาและจำนวนผู้ส่ง"""
    if not assignments:
        return {}
    by_id = {assignment.id: assignment for assignment in assignments}
    now = server_time(db)
    students = (
        select(func.count()).where(Enrollment.section_id == Section.id)
        .correlate(Section).scalar_subquery()
    )
    submitted = (
        select(func.count(Submission.user_id.distinct()))
        .join(Enrollment, and_(
            Enrollment.user_id == Submission.user_id, Enrollment.section_id == Section.id))
        .where(Submission.assignment_id == Assignment.id)
        .correlate(Section, Assignment).scalar_subquery()
    )
    rows = db.execute(
        select(Assignment.id, Section, Schedule, students, submitted)
        .join(Section, Section.course_id == Assignment.course_id)
        .outerjoin(Schedule, and_(
            Schedule.assignment_id == Assignment.id, Schedule.section_id == Section.id))
        .where(
            Assignment.id.in_(by_id),
            Section.id.in_(visible_sections(user).with_only_columns(Section.id)),
        )
        .order_by(Section.term.desc(), Section.name, Section.id)
    ).all()
    result: dict[int, list[ScheduleOut]] = {}
    for assignment_id, section, schedule, student_count, submitted_count in rows:
        result.setdefault(assignment_id, []).append(ScheduleOut(
            section_id=section.id, section_name=section.name, term=section.term,
            student_count=student_count, submitted_count=submitted_count,
            opens_at=schedule and schedule.opens_at, due_at=schedule and schedule.due_at,
            late_until=schedule and schedule.late_until,
            phase=schedule and phase(by_id[assignment_id], schedule, now),
        ))
    return result


# ---------- แก้ไขงาน ----------

def create_assignment(
    db: Session, user: User, course: Course, data: AssignmentIn, ip: str
) -> Assignment:
    if course.is_closed:
        raise Rejected("วิชานี้ปิดแล้ว จึงสร้างงานไม่ได้")
    assignment = Assignment(course_id=course.id, **_values(data))
    db.add(assignment)
    db.flush()
    _record(db, Action.ASSIGNMENT_CREATED, user, assignment, ip)
    db.commit()
    return assignment


def update_assignment(
    db: Session, user: User, assignment: Assignment, data: AssignmentIn, ip: str
) -> None:
    changed = [name for name, value in _values(data).items()
               if getattr(assignment, name) != value]
    if changed:
        for name in changed:
            setattr(assignment, name, _values(data)[name])
        if set(changed) & AFFECTS_SCORE:
            new_version(assignment)
        _record(db, Action.ASSIGNMENT_UPDATED, user, assignment, ip, fields=changed)
        db.commit()


def new_version(assignment: Assignment) -> None:
    """ผลที่ตรวจไปแล้วจะแสดงว่าไม่ล่าสุด จนกว่าผู้สอนจะสั่งตรวจซ้ำ"""
    assignment.tests_version = Assignment.tests_version + 1


def _values(data: AssignmentIn) -> dict[str, Any]:
    return data.model_dump() | {"allowed_languages": ",".join(data.allowed_languages)}


def set_status(db: Session, user: User, assignment: Assignment, status: str, ip: str) -> None:
    db.refresh(assignment, with_for_update=True)
    if assignment.status == status:
        return
    if status == "closed" and assignment.status == "draft":
        raise Rejected("งานนี้ยังเป็นฉบับร่าง จึงยังปิดไม่ได้")
    if status == "published":
        if not db.scalar(select(exists().where(TestCase.assignment_id == assignment.id))):
            raise Rejected("เพิ่มชุดทดสอบอย่างน้อยหนึ่งชุดก่อนเผยแพร่")
        if not db.scalar(select(exists().where(Schedule.assignment_id == assignment.id))):
            raise Rejected("กำหนดเวลาให้อย่างน้อยหนึ่งกลุ่มก่อนเผยแพร่")
    before, assignment.status = assignment.status, status
    _record(db, Action.ASSIGNMENT_STATUS_CHANGED, user, assignment, ip,
            status_from=before, status_to=status)
    db.commit()


def delete_assignment(db: Session, user: User, assignment: Assignment, ip: str) -> None:
    """ลบถาวรเฉพาะงานที่ไม่มีใครส่ง ไม่เช่นนั้นคะแนนและประวัติจะหายไปด้วย

    การส่งล็อกแถวงานเดียวกันก่อนบันทึก จึงไม่มีการส่งใดแทรกเข้ามาระหว่างตรวจกับลบ
    """
    db.refresh(assignment, with_for_update=True)
    if db.scalar(select(exists().where(Submission.assignment_id == assignment.id))):
        raise Rejected("งานนี้มีคนส่งแล้ว จึงลบไม่ได้ เพราะคะแนนและประวัติจะหายไปด้วย "
                       "ให้ปิดงานแทน")
    waiting = ("queued", "compiling", "running")
    if db.scalar(select(
        exists().where(TrialRun.assignment_id == assignment.id,
                       ExecutionJob.trial_id == TrialRun.id, ExecutionJob.status.in_(waiting))
        | exists().where(ReportExport.assignment_id == assignment.id,
                         ReportExport.status.in_(waiting)))):
        raise Rejected("กำลังทดลองรันหรือสร้างไฟล์รายงานของงานนี้อยู่ รอให้เสร็จแล้วลองอีกครั้ง")
    files = []
    for table in (BaseFile, ReferenceFile):
        files += db.scalars(delete(table).where(table.assignment_id == assignment.id)
                            .returning(table.storage_name))
    for trial_files in db.scalars(delete(TrialRun).where(TrialRun.assignment_id == assignment.id)
                                  .returning(TrialRun.files)):
        files += [file["storage_name"] for file in trial_files]
    files += [name for name in db.scalars(
        delete(ReportExport).where(ReportExport.assignment_id == assignment.id)
        .returning(ReportExport.storage_name)) if name]
    for table in (Schedule, TestCase, RubricPreview):
        db.execute(delete(table).where(table.assignment_id == assignment.id))
    db.execute(delete(Notification).where(
        Notification.kind.in_(("assignment", "deadline")),
        Notification.target_id == assignment.id))
    _record(db, Action.ASSIGNMENT_DELETED, user, assignment, ip)
    try:
        db.execute(delete(Assignment).where(Assignment.id == assignment.id)
                   .execution_options(synchronize_session=False))
        db.commit()
    except IntegrityError as error:  # มีข้อมูลอื่นอ้างถึงงานนี้ ฐานข้อมูลเป็นด่านสุดท้าย
        db.rollback()
        raise Rejected("งานนี้มีข้อมูลอื่นที่ต้องเก็บไว้ จึงลบไม่ได้ ให้ปิดงานแทน") from error
    storage.discard(files)


# ---------- กำหนดเวลา ----------

def list_schedules(db: Session, user: User, assignment: Assignment) -> list[ScheduleOut]:
    return _section_summaries(db, user, [assignment]).get(assignment.id, [])


def set_schedule(
    db: Session, user: User, assignment: Assignment, section: Section, data: ScheduleIn, ip: str
) -> None:
    if section.course_id != assignment.course_id:
        raise NotFound
    db.merge(Schedule(assignment_id=assignment.id, section_id=section.id, **data.model_dump()))
    _record(db, Action.SCHEDULE_SET, user, assignment, ip, section=section.name)
    db.commit()


def remove_schedule(
    db: Session, user: User, assignment: Assignment, section: Section, ip: str
) -> None:
    db.refresh(assignment, with_for_update=True)
    schedule = db.get(Schedule, (assignment.id, section.id))
    if schedule is None:
        raise NotFound
    if db.scalar(select(exists().where(
        Submission.assignment_id == assignment.id, Submission.section_id == section.id
    ))):
        raise Rejected("กลุ่มนี้มีการส่งงานแล้ว จึงเอางานออกไม่ได้ ให้แก้กำหนดเวลาแทน")
    db.delete(schedule)
    _record(db, Action.SCHEDULE_REMOVED, user, assignment, ip, section=section.name)
    db.commit()


# ---------- test case ----------

def list_test_cases(db: Session, user: User, assignment: Assignment) -> list[TestCaseOut]:
    cases = db.scalars(
        select(TestCase).where(TestCase.assignment_id == assignment.id)
        .order_by(TestCase.position, TestCase.id)
    )
    reveal = user.role != "student"
    return [test_case_out(item, reveal=reveal) for item in cases]


def test_case_out(item: TestCase, *, reveal: bool) -> TestCaseOut:
    """นักศึกษาเห็นว่ามี test case ที่ซ่อนอยู่ แต่ไม่ได้รับข้อมูลข้างใน"""
    result = TestCaseOut.model_validate(item)
    if item.is_hidden and not reveal:
        result.input_data = result.expected_output = None
    return result


def get_test_case(db: Session, user: User, case_id: int) -> tuple[TestCase, Assignment]:
    item = db.get(TestCase, case_id)
    if item is None:
        raise NotFound
    return item, get_assignment(db, user, item.assignment_id, manage=True)


def create_test_case(
    db: Session, user: User, assignment: Assignment, data: TestCaseIn, ip: str
) -> TestCase:
    db.refresh(assignment, with_for_update=True)
    count, last = db.execute(
        select(func.count(), func.max(TestCase.position))
        .where(TestCase.assignment_id == assignment.id)
    ).one()
    if count >= MAX_TEST_CASES:
        raise Rejected(f"มีชุดทดสอบได้ไม่เกิน {MAX_TEST_CASES} ชุดต่องาน")
    item = TestCase(assignment_id=assignment.id, position=(last or 0) + 1, **data.model_dump())
    db.add(item)
    new_version(assignment)
    _record(db, Action.TEST_CASE_CREATED, user, assignment, ip)
    db.commit()
    return item


def update_test_case(
    db: Session, user: User, item: TestCase, assignment: Assignment, data: TestCaseIn, ip: str
) -> TestCase:
    values = data.model_dump()
    changed = {name for name, value in values.items() if getattr(item, name) != value}
    if not changed:
        return item
    for name in changed:
        setattr(item, name, values[name])
    if changed != {"is_hidden"}:
        new_version(assignment)
    _record(db, Action.TEST_CASE_UPDATED, user, assignment, ip)
    db.commit()
    return item


def delete_test_case(
    db: Session, user: User, item: TestCase, assignment: Assignment, ip: str
) -> None:
    db.refresh(assignment, with_for_update=True)
    others = exists().where(TestCase.assignment_id == assignment.id, TestCase.id != item.id)
    if assignment.status == "published" and not db.scalar(select(others)):
        raise Rejected("งานที่เผยแพร่แล้วต้องมีชุดทดสอบอย่างน้อยหนึ่งชุด")
    db.delete(item)
    new_version(assignment)
    _record(db, Action.TEST_CASE_DELETED, user, assignment, ip)
    db.commit()


def reorder_test_cases(
    db: Session, user: User, assignment: Assignment, ids: list[int], ip: str
) -> None:
    db.refresh(assignment, with_for_update=True)
    cases = {item.id: item for item in db.scalars(
        select(TestCase).where(TestCase.assignment_id == assignment.id))}
    if sorted(ids) != sorted(cases):
        raise Rejected("รายการชุดทดสอบเปลี่ยนไปแล้ว กรุณาโหลดหน้าใหม่")
    for position, case_id in enumerate(ids, 1):
        cases[case_id].position = position
    _record(db, Action.TEST_CASES_REORDERED, user, assignment, ip)
    db.commit()


def _record(
    db: Session, action: Action, user: User, assignment: Assignment, ip: str, **detail: Any
) -> None:
    audit.record(
        db, action, ip=ip, actor_id=user.id,
        detail={"course": assignment.course.code if assignment.course else None,
                "assignment": assignment.title, **detail},
    )
