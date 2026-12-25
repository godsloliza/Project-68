"""ภาพรวมของนักศึกษาหนึ่งคน ผู้สอนเห็นเฉพาะส่วนที่อยู่ในกลุ่มที่ตนสอน"""
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Assignment,
    Course,
    Enrollment,
    ExecutionJob,
    Section,
    SimilarityResult,
    SimilarityRun,
    Submission,
    TestCase,
    TestResult,
    User,
)
from app.schemas.common import PageParams
from app.schemas.course import StudentOut
from app.schemas.student import (
    StudentDetailOut,
    StudentPair,
    StudentRow,
    StudentSection,
    StudentWork,
)
from app.services import reports, similarity
from app.services.avatars import is_my_student
from app.services.courses import Forbidden, NotFound, visible_section_ids
from app.services.users import matches

PAIRS_SHOWN = 50


def listing(
    db: Session, user: User, page: PageParams, *, search: str = "", sent: bool | None = None,
) -> tuple[list[StudentRow], int]:
    """ทุกคนในกลุ่มที่ผู้ดูเห็น คนที่ส่งแล้วนับเหมือน submitters ของหน้าภาพรวม"""
    if user.role == "student":
        raise Forbidden
    work = reports.by_student(user)
    count = {name: func.coalesce(work.c[name], 0).label(name)
             for name in ("expected", "submitted", "passed")}
    stmt = (
        select(User, *count.values(), work.c.average_percent)
        .outerjoin(work, work.c.user_id == User.id)
        .where(User.id.in_(select(Enrollment.user_id).where(
            Enrollment.section_id.in_(visible_section_ids(user)))))
    )
    if word := search.strip():
        stmt = stmt.where(matches(word))
    if sent is not None:
        stmt = stmt.where(count["submitted"] > 0 if sent else count["submitted"] == 0)
    total = db.scalar(select(func.count()).select_from(
        stmt.with_only_columns(User.id).subquery())) or 0
    rows = db.execute(stmt.order_by(User.student_code.nulls_last(), User.id)
                      .limit(page.limit).offset(page.offset))
    return [StudentRow(student=StudentOut.model_validate(row.User), expected=row.expected,
                       submitted=row.submitted, passed=row.passed,
                       average_percent=row.average_percent) for row in rows], total


def detail(db: Session, user: User, student_id: int) -> StudentDetailOut:
    if user.role == "student":
        raise Forbidden
    student = db.get(User, student_id)
    # คนที่ไม่ได้สอนตอบเหมือนไม่มีคนนี้ จึงไล่เลขหาไม่ได้
    if student is None or student.role != "student" or (
            user.role != "admin" and not is_my_student(db, user, student_id)):
        raise NotFound
    work = reports.work_of(user, student_id)
    tests = _tests(db, work)
    rows = db.execute(
        select(work, Assignment.title, Course.code, Course.name)
        .join(Assignment, Assignment.id == work.c.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
        .order_by(Course.code, work.c.due_at.nulls_last(), Assignment.id))
    sections = db.execute(
        select(Section, Course).join(Course, Course.id == Section.course_id)
        .join(Enrollment, Enrollment.section_id == Section.id)
        .where(Enrollment.user_id == student_id, Section.id.in_(visible_section_ids(user)))
        .order_by(Course.code, Section.name))
    return StudentDetailOut(
        student=StudentOut.model_validate(student),
        sections=[StudentSection(id=section.id, name=section.name, term=section.term,
                                 course_code=course.code, course_name=course.name)
                  for section, course in sections],
        totals=reports.work_totals(db, work),
        work=[StudentWork(
            assignment_id=row.assignment_id, course_code=row.code, course_name=row.name,
            title=row.title, max_score=row.max_score, due_at=row.due_at, state=row.state,
            submission_id=row.submission_id, attempts=row.attempt or 0,
            submitted_at=row.submitted_at, status=row.status, score=row.score,
            section_name=row.section_name, language=row.language,
            **dict(zip(("tests_passed", "tests_total", "tests_percent"),
                       tests.get(row.submission_id, (None, None, None)), strict=True)))
              for row in rows],
        analysed=_analysed(db, _mine(user, student_id)),
        similar=_pairs(db, user, student_id),
    )


def _tests(db: Session, work) -> dict[int, tuple[int, int, float]]:
    """ร้อยละความถูกต้อง: น้ำหนักของ test case ที่ผ่านต่อน้ำหนักทั้งหมด ของการส่งครั้งล่าสุด"""
    ok = TestResult.verdict == "accepted"
    rows = db.execute(
        select(ExecutionJob.submission_id, func.count().filter(ok), func.count(),
               func.coalesce(func.sum(TestCase.weight).filter(ok), 0), func.sum(TestCase.weight))
        .join(TestResult, TestResult.job_id == ExecutionJob.id)
        .join(TestCase, TestCase.id == TestResult.test_case_id)
        .where(ExecutionJob.submission_id.in_(select(work.c.submission_id)))
        .group_by(ExecutionJob.submission_id))
    return {key: (passed, total, round(100 * got / whole, 1) if whole else 0.0)
            for key, passed, total, got, whole in rows}


def _mine(user: User, student_id: int) -> Select:
    """การส่งของคนนี้ที่ผู้ดูเห็นได้"""
    mine = select(Submission.id).where(Submission.user_id == student_id)
    if user.role != "admin":
        # ของคนนี้ในกลุ่มอื่นไม่ใช่เรื่องของผู้สอนคนนี้ แม้คู่ของเขาจะอยู่ในกลุ่มที่สอน
        mine = mine.where(Submission.section_id.in_(visible_section_ids(user)))
    return mine


def _analysed(db: Session, mine: Select) -> int:
    return db.scalar(
        select(func.count(SimilarityRun.assignment_id.distinct()))
        .join(Submission, and_(Submission.assignment_id == SimilarityRun.assignment_id,
                               Submission.language == SimilarityRun.language,
                               Submission.submitted_at <= SimilarityRun.created_at))
        .where(SimilarityRun.id.in_(similarity.latest_runs()), Submission.id.in_(mine))) or 0


def _pairs(db: Session, user: User, student_id: int) -> list[StudentPair]:
    """จากผลล่าสุดของแต่ละงานและภาษา คู่ที่ควรดูก่อน"""
    mine = _mine(user, student_id)
    stmt = (
        select(SimilarityResult, SimilarityRun)
        .join(SimilarityRun, SimilarityRun.id == SimilarityResult.run_id)
        .where(SimilarityRun.id.in_(similarity.latest_runs()), similarity.notable(),
               or_(SimilarityResult.first_id.in_(mine), SimilarityResult.second_id.in_(mine)))
        .options(joinedload(SimilarityRun.assignment), *(
            joinedload(side).joinedload(part)
            for side in (SimilarityResult.first, SimilarityResult.second)
            for part in (Submission.user, Submission.section)))
        .order_by(similarity.by_level(), SimilarityResult.structure.desc().nulls_last(),
                  SimilarityResult.id)
        .limit(PAIRS_SHOWN)
    )
    viewer = similarity.Viewer.of(db, user)
    found = []
    for pair, run in db.execute(stmt):
        other = pair.second if pair.first.user_id == student_id else pair.first
        shown = similarity.pair_out(pair, viewer)
        found.append(StudentPair(
            id=pair.id, assignment_id=run.assignment_id, assignment_title=run.assignment.title,
            language=run.language, other=viewer.member(other), level=shown.level,
            average=shown.average, structure=shown.structure, is_identical=shown.is_identical,
            review=shown.review))
    return found
