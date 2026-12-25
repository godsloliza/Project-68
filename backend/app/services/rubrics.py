"""เกณฑ์คะแนนแยกด้านของแต่ละงาน และเฉลยอ้างอิง

ผู้รับผิดชอบวิชาเป็นผู้แก้ ผู้สอนกลุ่มอื่นของวิชาดูได้ นักศึกษาเห็นเพียงน้ำหนักและข้อที่เปิดเผย
การแก้เกณฑ์ไม่เปลี่ยนคะแนนที่ให้ไปแล้ว ผลเดิมแสดงว่าไม่ล่าสุดจนกว่าผู้สอนจะสั่งตรวจซ้ำ
"""
import hashlib
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Assignment, Grade, ReferenceFile, RubricPreview, Submission, User
from app.schemas.assignment import FileContentOut, FileOut
from app.schemas.course import StudentOut
from app.schemas.rubric import Rubric
from app.schemas.scoring import ExampleOut, PreviewOut, PreviewRow, ReferenceOut, RubricOut
from app.services import audit, grading, storage
from app.services.assignments import new_version
from app.services.audit import Action
from app.services.courses import NotFound, Rejected, can_edit_course, visible_section_ids
from app.services.submissions import read_file
from app.services.uploads import SourceFile

MAX_SOLUTIONS = 5  # ต่อภาษา


def references(db: Session, assignment_id: int, language: str | None = None):
    stmt = select(ReferenceFile).where(ReferenceFile.assignment_id == assignment_id).order_by(
        ReferenceFile.language, ReferenceFile.solution, ReferenceFile.path)
    if language:
        stmt = stmt.where(ReferenceFile.language == language)
    return db.scalars(stmt).all()


def out(db: Session, user: User, assignment: Assignment) -> RubricOut:
    db.expire_all()
    solutions: dict[tuple[str, int], list[ReferenceFile]] = {}
    for file in references(db, assignment.id):
        solutions.setdefault((file.language, file.solution), []).append(file)
    known = {language for language, _ in solutions}
    return RubricOut(
        rubric=assignment.rubric, version=assignment.rubric_version,
        can_edit=can_edit_course(user, assignment.course),
        references=[ReferenceOut(language=language, solution=solution,
                                 files=[FileOut.model_validate(file) for file in files])
                    for (language, solution), files in solutions.items()],
        missing_references=[language for language in assignment.allowed_languages.split(",")
                            if language not in known])


def set_rubric(
    db: Session, user: User, assignment: Assignment, rubric: Rubric | None, ip: str
) -> None:
    db.refresh(assignment, with_for_update=True)
    value = rubric.model_dump() if rubric else None
    if assignment.rubric == value:
        return
    before, assignment.rubric = assignment.rubric, value
    assignment.rubric_version += 1
    new_version(assignment)
    _record(db, Action.RUBRIC_UPDATED, user, assignment, ip, version=assignment.rubric_version,
            weights_from=before and before["weights"], weights_to=value and value["weights"],
            elements=len(value["elements"]) if value else 0)
    db.commit()


# ---------- เฉลยอ้างอิง ----------

def add_reference(
    db: Session, user: User, assignment: Assignment, language: str, files: list[SourceFile],
    ip: str,
) -> None:
    if language not in assignment.allowed_languages.split(","):
        raise Rejected("งานนี้ไม่รับภาษาที่เลือก")
    db.refresh(assignment, with_for_update=True)
    numbers = {file.solution for file in references(db, assignment.id, language)}
    if len(numbers) >= MAX_SOLUTIONS:
        raise Rejected(f"เพิ่มเฉลยได้ภาษาละไม่เกิน {MAX_SOLUTIONS} แบบ")
    solution = max(numbers, default=0) + 1
    saved: list[str] = []
    try:
        for file in files:
            saved.append(storage.save(file.content))
            db.add(ReferenceFile(
                assignment_id=assignment.id, language=language, solution=solution, path=file.path,
                storage_name=saved[-1], size=len(file.content),
                sha256=hashlib.sha256(file.content).hexdigest()))
        structure_changed(assignment)
        _record(db, Action.REFERENCE_UPDATED, user, assignment, ip, language=language,
                count=len(files))
        db.commit()
    except BaseException:
        db.rollback()
        storage.discard(saved)
        raise


def remove_reference(
    db: Session, user: User, assignment: Assignment, language: str, solution: int, ip: str
) -> None:
    db.refresh(assignment, with_for_update=True)
    unused = db.scalars(delete(ReferenceFile).where(
        ReferenceFile.assignment_id == assignment.id, ReferenceFile.language == language,
        ReferenceFile.solution == solution).returning(ReferenceFile.storage_name)).all()
    if not unused:
        raise NotFound
    structure_changed(assignment)
    _record(db, Action.REFERENCE_UPDATED, user, assignment, ip, language=language, count=0)
    db.commit()
    storage.discard(list(unused))


def structure_changed(assignment: Assignment) -> None:
    """เฉลยหรือโค้ดตั้งต้นเปลี่ยน มีผลต่อคะแนนเฉพาะงานที่ให้คะแนนโครงสร้าง"""
    if assignment.rubric and assignment.rubric["weights"]["structure"]:
        new_version(assignment)


def reference_content(db: Session, assignment: Assignment, file_id: int) -> FileContentOut:
    file = db.get(ReferenceFile, file_id)
    if file is None or file.assignment_id != assignment.id:
        raise NotFound
    return read_file(file)


# ---------- ตัวอย่างผลก่อนใช้ ----------

def examples(rubric: Rubric, max_score: int, late_penalty_percent: int) -> list[ExampleOut]:
    """กรณีสมมติ คิดด้วยสูตรเดียวกับที่ใช้จริง"""
    value = rubric.model_dump()
    every = [True] * len(value["elements"])
    half = [number % 2 == 0 for number in range(len(every))]
    whole = [(1, True)] * 4
    cases = {
        "perfect": (0, grading.Facts(True, whole, 100, 100, every, issues=0)),
        "late": (late_penalty_percent, grading.Facts(True, whole, 100, 100, every, issues=0)),
        "half": (0, grading.Facts(True, [(1, True), (1, True), (1, False), (1, False)], 80, 60,
                                  every, issues=2)),
        "broken": (0, grading.Facts(False, (), 70, 60, half)),
        "empty": (0, grading.Facts(True, [(1, False)] * 4, 0, 0,
                                   [item["kind"] == "no_call" for item in value["elements"]],
                                   issues=0)),
    }
    if not late_penalty_percent:
        del cases["late"]
    result = []
    for name, (late, facts) in cases.items():
        score, breakdown = grading.evaluate(value, 0, max_score, late, facts)
        result.append(ExampleOut(name=name, score=score, breakdown=breakdown))
    return result


def start_preview(db: Session, user: User, assignment: Assignment, rubric: Rubric) -> None:
    """เก็บเฉพาะครั้งล่าสุดของแต่ละคน แถวเดิมที่ถูกลบทำให้ worker บันทึกผลเก่าไม่ได้"""
    db.execute(delete(RubricPreview).where(
        RubricPreview.assignment_id == assignment.id, RubricPreview.user_id == user.id))
    db.add(RubricPreview(assignment_id=assignment.id, user_id=user.id,
                         rubric=rubric.model_dump()))
    db.commit()


def preview(db: Session, user: User, assignment: Assignment) -> PreviewOut | None:
    """แถวของกลุ่มที่ผู้ใช้ไม่ได้สอนถูกตัดออก"""
    db.expire_all()
    item = db.scalar(select(RubricPreview).where(
        RubricPreview.assignment_id == assignment.id, RubricPreview.user_id == user.id)
        .order_by(RubricPreview.id.desc()).limit(1))
    if item is None:
        return None
    submissions = {row.id: row for row in db.scalars(
        select(Submission).where(
            Submission.id.in_([row["submission_id"] for row in item.results]),
            Submission.section_id.in_(visible_section_ids(user)))
        .options(joinedload(Submission.user), joinedload(Submission.grade)))}
    rows = []
    for row in item.results:
        if submission := submissions.get(row["submission_id"]):
            grade: Grade | None = submission.grade
            rows.append(PreviewRow(
                submission_id=submission.id, student=StudentOut.model_validate(submission.user),
                attempt=submission.attempt, before=grade.auto_score if grade else None,
                after=row["score"], breakdown=row["breakdown"],
                is_overridden=grade is not None and grade.override_score is not None))
    rows.sort(key=lambda row: (row.student.student_code or "", row.submission_id))
    return PreviewOut(status=item.status, rubric=item.rubric, created_at=item.created_at, rows=rows)


def latest_ids(assignment_id: int):
    newest = select(Submission.user_id, func.max(Submission.attempt).label("attempt")).where(
        Submission.assignment_id == assignment_id).group_by(Submission.user_id).subquery()
    return select(Submission.id).join(
        newest, (newest.c.user_id == Submission.user_id)
        & (newest.c.attempt == Submission.attempt)).where(
        Submission.assignment_id == assignment_id)


def _record(
    db: Session, action: Action, user: User, assignment: Assignment, ip: str, **detail: Any
) -> None:
    audit.record(
        db, action, ip=ip, actor_id=user.id,
        detail={"course": assignment.course.code, "assignment": assignment.title, **detail})
