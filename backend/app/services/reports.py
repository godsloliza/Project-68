"""ตัวเลขของรายงานและหน้าภาพรวม

ทุกยอดมาจาก _work เพียงที่เดียว: ผู้เรียนหนึ่งคนในงานหนึ่งที่เปิดให้กลุ่มของเขาแล้ว กับการส่งครั้งล่าสุด
ยอดในหน้าภาพรวมจึงเท่ากับผลรวมของรายงานเสมอ
"""
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import (
    Assignment,
    Course,
    Enrollment,
    ExecutionJob,
    Grade,
    Schedule,
    Section,
    Submission,
    TestCase,
    TestResult,
    User,
)
from app.schemas.common import PageParams
from app.schemas.course import StudentOut
from app.schemas.report import (
    CaseRate,
    ComponentRate,
    DayCount,
    MyReport,
    MyResult,
    ReportOut,
    ReportRow,
    SectionChoice,
    WorkTotals,
)
from app.services import grading, similarity
from app.services.assignments import get_assignment
from app.services.courses import Forbidden, NotFound, get_section, visible_section_ids
from app.services.submissions import _visible

# เวลาไทยไม่มีการปรับฤดูกาล จึงไม่ต้องพึ่งฐานข้อมูลเขตเวลาของเครื่อง
THAI_TIME = timezone(timedelta(hours=7))
TREND_DAYS = 14
SCORES_SHOWN = 8
UNCHECKED = ("queued", "system_error")


def _work(
    user: User, assignment_id: int | None = None, section_id: int | None = None,
    student_id: int | None = None,
):
    latest = (
        select(Submission.id, Submission.assignment_id, Submission.user_id, Submission.attempt,
               Submission.submitted_at, Submission.is_late, Submission.status,
               Submission.language)
        .ext(distinct_on(Submission.assignment_id, Submission.user_id))
        .order_by(Submission.assignment_id, Submission.user_id, Submission.attempt.desc())
    )
    stmt = (
        select(Assignment.id.label("assignment_id"), Assignment.max_score, Schedule.due_at,
               Section.id.label("section_id"), Section.name.label("section_name"),
               Enrollment.user_id)
        .select_from(Assignment)
        .join(Schedule, Schedule.assignment_id == Assignment.id)
        .join(Section, Section.id == Schedule.section_id)
        .join(Enrollment, Enrollment.section_id == Section.id)
        .where(Assignment.status != "draft", Schedule.opens_at <= func.now())
    )
    if user.role == "student":
        stmt = stmt.where(Enrollment.user_id == user.id)
        latest = latest.where(Submission.user_id == user.id)
    else:
        stmt = stmt.where(Section.id.in_(visible_section_ids(user)))
    if student_id:
        stmt = stmt.where(Enrollment.user_id == student_id)
        latest = latest.where(Submission.user_id == student_id)
    if assignment_id:
        stmt = stmt.where(Assignment.id == assignment_id)
        latest = latest.where(Submission.assignment_id == assignment_id)
    if section_id:
        stmt = stmt.where(Section.id == section_id)
    sent = latest.subquery()
    ended = func.coalesce(
        func.coalesce(Schedule.late_until, Schedule.due_at) < func.now(), False)
    return (
        stmt.outerjoin(sent, and_(sent.c.assignment_id == Assignment.id,
                                  sent.c.user_id == Enrollment.user_id))
        .outerjoin(Grade, Grade.submission_id == sent.c.id)
        .add_columns(
            sent.c.id.label("submission_id"), sent.c.attempt, sent.c.submitted_at,
            sent.c.is_late, sent.c.status, sent.c.language,
            func.coalesce(Grade.override_score, Grade.auto_score).label("score"),
            Grade.breakdown,
            case((sent.c.is_late, "late"), (sent.c.id.is_not(None), "on_time"),
                 (ended | (Assignment.status == "closed"), "missing"),
                 else_="not_yet").label("state"))
        .subquery()
    )


def _outcomes(c: Any) -> dict[str, Any]:
    """เงื่อนไขเดียวกันทั้งตอนนับและตอนแสดงรายการ"""
    return {
        "submitted": c.submission_id.is_not(None),
        "late": c.state == "late",
        "passed": c.status == "accepted",
        "failed": c.status.not_in(("accepted", *UNCHECKED)),
    }


def submission_ids(user: User, outcome: str) -> Select[Any]:
    """การส่งครั้งล่าสุดที่นับอยู่ในยอดหนึ่งของ WorkTotals"""
    work = _work(user)
    return select(work.c.submission_id).where(_outcomes(work.c)[outcome])


def _totals(db: Session, work: Any) -> WorkTotals:
    c = work.c
    outcomes = _outcomes(c)
    row = db.execute(select(
        func.count().label("expected"),
        func.count(c.submission_id).label("submitted"),
        *(func.count().filter(c.state == state).label(state)
          for state in ("late", "missing", "not_yet")),
        func.count().filter(outcomes["passed"]).label("passed"),
        func.count().filter(outcomes["failed"]).label("failed"),
        func.count().filter(c.status.in_(UNCHECKED)).label("waiting"),
        func.count(c.user_id.distinct()).label("students"),
        func.count(c.user_id.distinct()).filter(c.submission_id.is_not(None))
        .label("submitters"),
        func.round(func.avg(c.score * 100 / c.max_score), 1).label("average_percent"),
    ).select_from(work)).one()
    return WorkTotals(**row._mapping)


def work_of(user: User, student_id: int) -> Any:
    """งานของนักศึกษาหนึ่งคนเท่าที่ผู้ดูเห็น"""
    return _work(user, student_id=student_id)


def by_student(user: User) -> Any:
    """ยอดของนักศึกษาแต่ละคนเท่าที่ผู้ดูเห็น"""
    work = _work(user)
    c = work.c
    return (
        select(c.user_id, func.count().label("expected"),
               func.count(c.submission_id).label("submitted"),
               func.count().filter(_outcomes(c)["passed"]).label("passed"),
               func.round(func.avg(c.score * 100 / c.max_score), 1).label("average_percent"))
        .group_by(c.user_id).subquery())


def work_totals(db: Session, work: Any) -> WorkTotals:
    return _totals(db, work)


def totals(db: Session, user: User) -> WorkTotals:
    return _totals(db, _work(user))


def latest_scores(db: Session, user: User) -> list[dict[str, Any]]:
    """คะแนนเฉลี่ยของงานล่าสุดที่มีคะแนนแล้ว"""
    work = _work(user)
    c = work.c
    rows = db.execute(
        select(Assignment.id, Assignment.title, func.count(c.score).label("graded"),
               func.round(func.avg(c.score * 100 / c.max_score), 1).label("average_percent"))
        .join(work, c.assignment_id == Assignment.id)
        .where(c.score.is_not(None))
        .group_by(Assignment.id)
        .order_by(Assignment.id.desc()).limit(SCORES_SHOWN))
    return [dict(row._mapping) for row in reversed(rows.all())]


def trend(db: Session, user: User) -> list[DayCount]:
    """จำนวนครั้งที่ส่งในแต่ละวันตามเวลาไทย รวมการส่งทุกครั้ง"""
    today = datetime.now(THAI_TIME).date()
    days = [today - timedelta(days=ago) for ago in reversed(range(TREND_DAYS))]
    start = datetime(days[0].year, days[0].month, days[0].day, tzinfo=THAI_TIME)
    day = func.date(func.timezone("Asia/Bangkok", Submission.submitted_at))
    counts = dict(db.execute(
        select(day, func.count()).where(_visible(user), Submission.submitted_at >= start)
        .group_by(day)).all())
    return [DayCount(day=item, submissions=counts.get(item, 0)) for item in days]


# ---------- รายงานของงานหนึ่ง ----------

def check(db: Session, user: User, assignment_id: int, section_id: int | None) -> Assignment:
    if user.role == "student":
        raise Forbidden
    assignment = get_assignment(db, user, assignment_id)
    if assignment.status == "draft":
        raise NotFound
    if section_id and get_section(
            db, user, section_id, manage=True).course_id != assignment.course_id:
        raise NotFound
    return assignment


def report(db: Session, user: User, assignment_id: int, section_id: int | None) -> ReportOut:
    assignment = check(db, user, assignment_id, section_id)
    work = _work(user, assignment_id, section_id)
    c = work.c
    average, highest, lowest = db.execute(
        select(func.round(func.avg(c.score), 2), func.max(c.score), func.min(c.score))).one()
    bucket = func.least(func.floor(c.score * 10 / c.max_score), 9)
    counts = dict(db.execute(
        select(bucket, func.count()).where(c.score.is_not(None)).group_by(bucket)).all())
    sections = db.scalars(
        select(Section).join(Schedule, Schedule.section_id == Section.id)
        .where(Schedule.assignment_id == assignment_id, Schedule.opens_at <= func.now(),
               Section.id.in_(visible_section_ids(user)))
        .order_by(Section.term.desc(), Section.name, Section.id))
    return ReportOut(
        assignment_id=assignment.id, assignment_title=assignment.title,
        course_code=assignment.course.code, course_name=assignment.course.name,
        max_score=assignment.max_score, status=assignment.status,
        sections=[SectionChoice(id=item.id, name=item.name, term=item.term)
                  for item in sections],
        totals=_totals(db, work), average=average, highest=highest, lowest=lowest,
        distribution=[counts.get(number, 0) for number in range(10)],
        cases=_case_rates(db, assignment_id, work), components=_components(db, work),
        similarity=similarity.totals(db, user, assignment_id, section_id),
    )


def _case_rates(db: Session, assignment_id: int, work: Any) -> list[CaseRate]:
    """เฉพาะ test case ที่ยังมีอยู่ และผลของการส่งครั้งล่าสุดที่โค้ดคอมไพล์ผ่าน"""
    results = (
        select(TestResult.test_case_id, TestResult.verdict)
        .join(ExecutionJob, ExecutionJob.id == TestResult.job_id)
        .where(ExecutionJob.submission_id.in_(select(work.c.submission_id)))
        .subquery()
    )
    rows = db.execute(
        select(TestCase.is_hidden, TestCase.weight, func.count(results.c.test_case_id),
               func.count().filter(results.c.verdict == "accepted"))
        .outerjoin(results, results.c.test_case_id == TestCase.id)
        .where(TestCase.assignment_id == assignment_id)
        .group_by(TestCase.id).order_by(TestCase.position, TestCase.id))
    return [CaseRate(position=number, is_hidden=hidden, weight=weight, total=total, passed=passed)
            for number, (hidden, weight, total, passed) in enumerate(rows, 1)]


def _components(db: Session, work: Any) -> list[ComponentRate]:
    found: dict[str, list[dict[str, Any]]] = {}
    for breakdown in db.scalars(select(work.c.breakdown).where(work.c.breakdown.is_not(None))):
        for item in breakdown["components"]:
            if item["percent"] is not None:
                found.setdefault(item["key"], []).append(item)
    return [
        ComponentRate(key=key, weight=found[key][-1]["weight"], count=len(found[key]),
                      percent=round(sum(item["percent"] for item in found[key]) / len(found[key]),
                                    1))
        for key in grading.COMPONENTS if key in found
    ]


def _row_parts(breakdown: dict[str, Any] | None) -> dict[str, Any]:
    if breakdown is None:
        return {}
    return {"components": {item["key"]: item["earned"] for item in breakdown["components"]},
            "deducted": round(breakdown["before"] - breakdown["total"], 2)}


def rows(
    db: Session, user: User, assignment_id: int, section_id: int | None, *,
    state: str | None = None, page: PageParams | None = None,
) -> tuple[list[ReportRow], int]:
    check(db, user, assignment_id, section_id)
    work = _work(user, assignment_id, section_id)
    stmt: Select[Any] = select(User, *work.c).join(work, work.c.user_id == User.id)
    if state == "submitted":
        stmt = stmt.where(work.c.submission_id.is_not(None))
    elif state:
        stmt = stmt.where(work.c.state == state)
    total = db.scalar(select(func.count()).select_from(
        stmt.with_only_columns(User.id).subquery())) or 0
    stmt = stmt.order_by(work.c.section_name, User.student_code.nulls_last(), User.id)
    if page:
        stmt = stmt.limit(page.limit).offset(page.offset)
    return [
        ReportRow(student=StudentOut.model_validate(row.User), section_name=row.section_name,
                  submission_id=row.submission_id, attempts=row.attempt or 0,
                  submitted_at=row.submitted_at, is_late=row.is_late, status=row.status,
                  language=row.language, score=row.score, state=row.state,
                  **_row_parts(row.breakdown))
        for row in db.execute(stmt)
    ], total


# ---------- ผลของนักศึกษาเอง ----------

def mine(db: Session, user: User) -> MyReport:
    if user.role != "student":
        raise Forbidden
    work = _work(user)
    items = db.execute(
        select(work, Assignment.title, Course.code, Course.name)
        .join(Assignment, Assignment.id == work.c.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
        .order_by(Course.code, work.c.due_at.nulls_last(), Assignment.id))
    return MyReport(totals=_totals(db, work), items=[
        MyResult(
            assignment_id=row.assignment_id, course_code=row.code, course_name=row.name,
            title=row.title, max_score=row.max_score, due_at=row.due_at, state=row.state,
            submission_id=row.submission_id, attempts=row.attempt or 0,
            submitted_at=row.submitted_at, status=row.status, score=row.score)
        for row in items
    ])
