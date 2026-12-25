"""ความคล้ายของโค้ดในฝั่งเว็บ เว็บเพิ่มงานเข้าคิวและอ่านผลเท่านั้น ตัววิเคราะห์อยู่ใน backend/worker

- ผู้สอนเห็นคู่ที่มีอย่างน้อยหนึ่งคนอยู่ในกลุ่มที่ตนสอน ส่วนคนที่อยู่กลุ่มอื่นเห็นเพียงโค้ดและชื่อกลุ่ม
- นักศึกษาไม่เห็นส่วนนี้เลย
- ไม่มีส่วนใดแตะคะแนน
"""
import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import (
    ColumnElement,
    Select,
    and_,
    case,
    delete,
    exists,
    func,
    literal,
    or_,
    select,
    true,
)
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, joinedload, selectinload

from app.models import (
    Assignment,
    BaseFile,
    Course,
    Schedule,
    Section,
    SimilarityResult,
    SimilarityRun,
    Submission,
    User,
)
from app.schemas.assignment import FileOut
from app.schemas.common import PageParams
from app.schemas.course import PersonOut, StudentOut
from app.schemas.report import SimilarityTotals
from app.schemas.similarity import (
    ClusterOut,
    FoundIn,
    FoundPair,
    FoundSummary,
    LanguageOut,
    MatchOut,
    MemberOut,
    PairDetailOut,
    PairOut,
    ProblemOut,
    ReviewIn,
    RunDetailOut,
    RunOut,
    SideFile,
    SideOut,
    SignalsOut,
    SimilarityOut,
)
from app.services import audit, storage
from app.services.assignments import get_assignment, new_version
from app.services.audit import Action
from app.services.courses import Forbidden, NotFound, Rejected, can_edit_course, visible_section_ids
from app.services.pagination import paginate
from app.services.submissions import read_file
from app.services.uploads import SOURCES, SourceFile

ACTIVE = ("queued", "running")
LEVELS = ("check", "some", "basic", "none")
NOTABLE = ("check", "some")  # ระดับที่แสดงเป็นรายการแรก
SHORT_TOKENS = 30  # ค่าเดียวกับ worker/similarity.py มีเทสต์ตรวจ
RUNS_SHOWN = 30
HIGH_PERCENT = 70  # ใช้สรุปจำนวนคู่ในรายงาน ไม่ใช่เกณฑ์ตัดสิน


# ---------- การส่งที่นำมาเทียบ ----------

def latest() -> Any:
    """การส่งครั้งล่าสุดของแต่ละคนในแต่ละงาน ทุกกลุ่มเรียน"""
    return (
        select(Submission.id, Submission.assignment_id, Submission.language,
               Submission.submitted_at)
        .ext(distinct_on(Submission.assignment_id, Submission.user_id))
        .order_by(Submission.assignment_id, Submission.user_id, Submission.attempt.desc())
    )


def candidates(db: Session, assignment_id: int) -> dict[str, set[int]]:
    newest = latest().where(Submission.assignment_id == assignment_id).subquery()
    found: dict[str, set[int]] = {}
    for submission_id, language in db.execute(select(newest.c.id, newest.c.language)):
        found.setdefault(language, set()).add(submission_id)
    return found


def base_files(db: Session, assignment_id: int) -> dict[str, list[BaseFile]]:
    found: dict[str, list[BaseFile]] = {}
    for file in db.scalars(select(BaseFile).where(BaseFile.assignment_id == assignment_id)
                           .order_by(BaseFile.path)):
        found.setdefault(file.language, []).append(file)
    return found


def base_sha(files: Iterable[BaseFile]) -> str | None:
    lines = [f"{file.path}\0{file.sha256}" for file in files]
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest() if lines else None


# ---------- เริ่มวิเคราะห์ ----------

def start(db: Session, user: User, assignment: Assignment, language: str, ip: str) -> SimilarityRun:
    if len(candidates(db, assignment.id).get(language, ())) < 2:
        raise Rejected("ต้องมีนักศึกษาส่งภาษานี้อย่างน้อยสองคน")
    run = SimilarityRun(assignment_id=assignment.id, language=language, created_by=user.id)
    db.add(run)
    _record(db, Action.SIMILARITY_STARTED, user, assignment, ip, language=language)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Rejected("กำลังวิเคราะห์ภาษานี้อยู่แล้ว") from None
    return run


def start_due(db: Session) -> int:
    """เริ่มเองหนึ่งครั้งหลังปิดรับครบทุกกลุ่ม ข้ามเมื่อผู้สอนวิเคราะห์ไว้แล้วหลังการส่งครั้งสุดท้าย"""
    ends = func.coalesce(Schedule.late_until, Schedule.due_at)
    accepting = exists().where(
        Schedule.assignment_id == Assignment.id, or_(ends.is_(None), ends >= func.now()))
    newest = latest().subquery()
    last = func.max(newest.c.submitted_at)
    done = exists().where(
        SimilarityRun.assignment_id == newest.c.assignment_id,
        SimilarityRun.language == newest.c.language,
        or_(SimilarityRun.created_by.is_(None), SimilarityRun.status.in_(ACTIVE),
            and_(SimilarityRun.status == "done", SimilarityRun.started_at > last)),
    )
    due = (
        select(newest.c.assignment_id, newest.c.language)
        .join(Assignment, Assignment.id == newest.c.assignment_id)
        .where(or_(Assignment.status == "closed", and_(
            Assignment.status == "published",
            exists().where(Schedule.assignment_id == Assignment.id), ~accepting)))
        .group_by(newest.c.assignment_id, newest.c.language)
        .having(func.count() >= 2, ~done)
    )
    started = db.scalars(
        insert(SimilarityRun).from_select(["assignment_id", "language"], due)
        .on_conflict_do_nothing().returning(SimilarityRun.id)).all()
    db.commit()
    return len(started)


# ---------- โค้ดตั้งต้น ----------

def set_base_code(
    db: Session, user: User, assignment: Assignment, language: str, files: list[SourceFile],
    ip: str,
) -> None:
    """แทนที่โค้ดตั้งต้นเดิมของภาษานี้ทั้งหมด รายการว่างคือลบ"""
    if files and language not in assignment.allowed_languages.split(","):
        raise Rejected("งานนี้ไม่รับภาษาที่เลือก")
    db.execute(select(Assignment.id).where(Assignment.id == assignment.id).with_for_update())
    unused = db.scalars(
        delete(BaseFile).where(
            BaseFile.assignment_id == assignment.id, BaseFile.language == language)
        .returning(BaseFile.storage_name)).all()
    saved: list[str] = []
    try:
        for file in files:
            saved.append(storage.save(file.content))
            db.add(BaseFile(
                assignment_id=assignment.id, language=language, path=file.path,
                storage_name=saved[-1], size=len(file.content),
                sha256=hashlib.sha256(file.content).hexdigest()))
        if assignment.rubric and assignment.rubric["weights"]["structure"]:
            new_version(assignment)  # โค้ดตั้งต้นไม่นับเป็นผลงาน จึงมีผลต่อคะแนนโครงสร้าง
        _record(db, Action.BASE_CODE_UPDATED, user, assignment, ip, language=language,
                count=len(files))
        db.commit()
    except BaseException:
        db.rollback()
        storage.discard(saved)
        raise
    storage.discard(list(unused))


# ---------- ภาพรวมของงาน ----------

def overview(db: Session, user: User, assignment: Assignment) -> SimilarityOut:
    db.expire_all()
    found, base = candidates(db, assignment.id), base_files(db, assignment.id)
    names = [name for name in SOURCES
             if name in assignment.allowed_languages.split(",") or name in found]
    runs = db.scalars(
        select(SimilarityRun).where(SimilarityRun.assignment_id == assignment.id)
        .options(joinedload(SimilarityRun.creator))
        .order_by(SimilarityRun.id.desc()).limit(RUNS_SHOWN)).all()
    notable = _count_notable(db, user, [run.id for run in runs])
    return SimilarityOut(
        can_edit=can_edit_course(user, assignment.course),
        languages=[
            LanguageOut(language=name, submissions=len(found.get(name, ())),
                        base_files=[FileOut.model_validate(file) for file in base.get(name, [])])
            for name in names
        ],
        runs=[_run_out(run, found, base).model_copy(update={
            "notable": notable.get(run.id, 0) if run.status == "done" else None}) for run in runs],
    )


def _run_out(
    run: SimilarityRun, found: dict[str, set[int]], base: dict[str, list[BaseFile]]
) -> RunOut:
    used = {member["submission_id"] for member in run.members}
    return RunOut(
        id=run.id, assignment_id=run.assignment_id, language=run.language, status=run.status,
        error=run.error, automatic=run.created_by is None,
        created_by=PersonOut.model_validate(run.creator) if run.creator else None,
        created_at=run.created_at, finished_at=run.finished_at, submissions=len(used),
        outdated=run.status == "done" and (
            used != found.get(run.language, set())
            or run.base_sha != base_sha(base.get(run.language, []))),
    )


# ---------- ผลหนึ่งครั้ง ----------

def get_run(db: Session, user: User, run_id: int) -> SimilarityRun:
    run = db.get(SimilarityRun, run_id)
    if run is None:
        raise NotFound
    get_assignment(db, user, run.assignment_id)
    return run


@dataclass
class Viewer:
    """ใช้ตัดสินว่าจะบอกชื่อเจ้าของการส่งหรือไม่"""

    sections: set[int] | None  # None = เห็นทุกกลุ่ม

    @classmethod
    def of(cls, db: Session, user: User) -> Viewer:
        if user.role == "admin":
            return cls(None)
        return cls(set(db.scalars(visible_section_ids(user))))

    def teaches(self, submission: Submission) -> bool:
        return self.sections is None or submission.section_id in self.sections

    def member(self, submission: Submission) -> MemberOut:
        known = self.teaches(submission)
        return MemberOut(
            submission_id=submission.id if known else None,
            student=StudentOut.model_validate(submission.user) if known else None,
            section_name=submission.section.name if submission.section else None)


def _visible_pairs(user: User, run_id: int) -> tuple[Select[Any], Any, Any]:
    """ทุกการอ่านคู่ต้องผ่านฟังก์ชันนี้"""
    first, second = aliased(Submission), aliased(Submission)
    stmt = (
        select(SimilarityResult)
        .join(first, first.id == SimilarityResult.first_id)
        .join(second, second.id == SimilarityResult.second_id)
        .where(SimilarityResult.run_id == run_id, _in_sections(user, first, second))
    )
    return stmt, first, second


def _in_sections(user: User, first: Any, second: Any) -> ColumnElement[bool]:
    if user.role == "admin":
        return true()
    if user.role != "teacher":
        raise Forbidden
    mine = visible_section_ids(user)
    return or_(first.section_id.in_(mine), second.section_id.in_(mine))


def _group(name: str) -> ColumnElement[bool]:
    return {
        "similar": and_(~SimilarityResult.is_short, or_(
            SimilarityResult.average.is_not(None), SimilarityResult.structure.is_not(None))),
        "identical": SimilarityResult.is_identical,
        "short": SimilarityResult.is_short,
        "notable": notable(),
        "all": true(),
        **{level: SimilarityResult.level == level for level in LEVELS},
    }[name]


def latest_runs() -> Select[Any]:
    """ผลล่าสุดของแต่ละงานและภาษา"""
    return select(func.max(SimilarityRun.id)).where(SimilarityRun.status == "done").group_by(
        SimilarityRun.assignment_id, SimilarityRun.language)


def by_level() -> ColumnElement[int]:
    return case({name: number for number, name in enumerate(LEVELS)},
                value=SimilarityResult.level, else_=len(LEVELS))


def notable() -> ColumnElement[bool]:
    """คู่ที่ควรเปิดดู ผลที่วิเคราะห์ก่อนมีระดับใช้ค่าของวิธีเดิม"""
    return or_(SimilarityResult.level.in_(NOTABLE), and_(
        SimilarityResult.level.is_(None), ~SimilarityResult.is_short, _at_least(HIGH_PERCENT)))


def _count_notable(db: Session, user: User, runs: Iterable[int]) -> dict[int, int]:
    first, second = aliased(Submission), aliased(Submission)
    return dict(db.execute(
        select(SimilarityResult.run_id, func.count())
        .join(first, first.id == SimilarityResult.first_id)
        .join(second, second.id == SimilarityResult.second_id)
        .where(SimilarityResult.run_id.in_(runs), _in_sections(user, first, second), notable())
        .group_by(SimilarityResult.run_id)).all())


def totals(
    db: Session, user: User, assignment_id: int | None = None, section_id: int | None = None
) -> SimilarityTotals:
    """สรุปจากผลล่าสุดของแต่ละงานและภาษา เฉพาะคู่ที่ผู้ใช้เห็นได้"""
    runs = _shown_runs(user, assignment_id)
    first, second = aliased(Submission), aliased(Submission)
    high = and_(~SimilarityResult.is_short, _at_least(HIGH_PERCENT))
    stmt = (
        select(func.count().filter(high), func.count().filter(SimilarityResult.is_identical),
               func.count().filter(high, SimilarityResult.review == "new"),
               func.count().filter(SimilarityResult.review == "suspected"),
               func.count().filter(notable()))
        .select_from(SimilarityResult)
        .join(first, first.id == SimilarityResult.first_id)
        .join(second, second.id == SimilarityResult.second_id)
        .where(SimilarityResult.run_id.in_(runs), _in_sections(user, first, second))
    )
    if section_id:
        stmt = stmt.where(
            or_(first.section_id == section_id, second.section_id == section_id))
    pairs, identical, unreviewed, suspected, worth_a_look = db.execute(stmt).one()
    return SimilarityTotals(
        runs=db.scalar(select(func.count()).select_from(runs.subquery())) or 0,
        high_percent=HIGH_PERCENT, pairs=pairs, identical=identical,
        unreviewed=unreviewed, suspected=suspected, notable=worth_a_look)


def _shown_runs(user: User, assignment_id: int | None = None) -> Select[Any]:
    runs = latest_runs()
    if assignment_id:
        return runs.where(SimilarityRun.assignment_id == assignment_id)
    if user.role == "admin":
        return runs
    return runs.where(SimilarityRun.assignment_id.in_(
        select(Schedule.assignment_id)
        .where(Schedule.section_id.in_(visible_section_ids(user)))))


# ---------- ทุกงานรวมกัน ----------

def _found(user: User) -> Select[Any]:
    """ฐานของหน้ารวม ใช้ผลและเงื่อนไขชุดเดียวกับ totals ยอดบนการ์ดจึงเท่ากับรายการเสมอ"""
    first, second = aliased(Submission), aliased(Submission)
    return (
        select(SimilarityResult, SimilarityRun).select_from(SimilarityResult)
        .join(SimilarityRun, SimilarityRun.id == SimilarityResult.run_id)
        .join(Assignment, Assignment.id == SimilarityRun.assignment_id)
        .join(Course, Course.id == Assignment.course_id)
        .join(first, first.id == SimilarityResult.first_id)
        .join(second, second.id == SimilarityResult.second_id)
        .where(SimilarityRun.id.in_(_shown_runs(user)), _in_sections(user, first, second))
    )


def _in_level(level: str) -> ColumnElement[bool]:
    if level == "unrated":
        return and_(SimilarityResult.level.is_(None), notable())
    return SimilarityResult.level == level


def found_summary(db: Session, user: User) -> FoundSummary:
    names = ("check", "some", "unrated", "basic", "none")
    rows = db.execute(
        _found(user).with_only_columns(
            Assignment.id, Assignment.title, Course.id, Course.code, Course.name,
            *(func.count().filter(_in_level(name)) for name in names))
        .group_by(Assignment.id, Course.id).order_by(Course.code, Assignment.title, Assignment.id))
    return FoundSummary(
        runs=db.scalar(select(func.count()).select_from(_shown_runs(user).subquery())) or 0,
        high_percent=HIGH_PERCENT,
        assignments=[
            FoundIn(assignment_id=key, title=title, course_id=course, course_code=code,
                    course_name=name, levels=dict(zip(names, counts, strict=True)))
            for key, title, course, code, name, *counts in rows])


def found_pairs(
    db: Session, user: User, page: PageParams, *, course_id: int | None = None,
    assignment_id: int | None = None, level: str | None = None,
) -> tuple[list[FoundPair], int]:
    """ไม่ระบุระดับคือคู่ที่ควรเปิดดูทั้งหมด"""
    stmt = _found(user).where(_in_level(level) if level else notable())
    if course_id:
        stmt = stmt.where(Course.id == course_id)
    if assignment_id:
        stmt = stmt.where(Assignment.id == assignment_id)
    total = db.scalar(select(func.count()).select_from(
        stmt.with_only_columns(SimilarityResult.id).subquery())) or 0
    rows = db.execute(
        stmt.options(
            joinedload(SimilarityRun.assignment).joinedload(Assignment.course),
            *(joinedload(side).joinedload(part)
              for side in (SimilarityResult.first, SimilarityResult.second)
              for part in (Submission.user, Submission.section)))
        .order_by(
            by_level(),
            func.greatest(SimilarityResult.average, SimilarityResult.structure)
            .desc().nulls_last(), SimilarityResult.id)
        .limit(page.limit).offset(page.offset))
    viewer = Viewer.of(db, user)
    return [
        FoundPair(
            **pair_out(pair, viewer).model_dump(), language=run.language,
            assignment_id=run.assignment_id, assignment_title=run.assignment.title,
            course_code=run.assignment.course.code, course_name=run.assignment.course.name,
            signals=_signals(pair))
        for pair, run in rows
    ], total


def run_detail(db: Session, user: User, run_id: int) -> RunDetailOut:
    db.expire_all()
    run = get_run(db, user, run_id)
    assignment, viewer = run.assignment, Viewer.of(db, user)
    submissions = {item.id: item for item in db.scalars(
        select(Submission)
        .where(Submission.id.in_([member["submission_id"] for member in run.members]))
        .options(joinedload(Submission.user), joinedload(Submission.section)))}
    pairs, _, _ = _visible_pairs(user, run.id)
    bucket = func.least(func.floor(SimilarityResult.average / 10), 9)
    counts = dict(db.execute(
        pairs.where(_group("similar"), SimilarityResult.average.is_not(None))
        .with_only_columns(bucket, func.count())
        .group_by(bucket)).all())
    groups = db.execute(pairs.with_only_columns(*(
        func.count().filter(_group(name)) for name in ("similar", "identical", "short")))).one()
    levels = dict(db.execute(
        pairs.where(SimilarityResult.level.is_not(None))
        .with_only_columns(SimilarityResult.level, func.count())
        .group_by(SimilarityResult.level)).all())
    problems = [
        ProblemOut(**viewer.member(submissions[member["submission_id"]]).model_dump(),
                   state=member["state"], structure=member.get("structure"))
        for member in run.members
        if (member["state"] != "ok" or member.get("structure") not in (None, "ok"))
        and viewer.teaches(submissions[member["submission_id"]])
    ]
    clusters = [
        ClusterOut(average=cluster["average"], members=[
            viewer.member(submissions[key]) for key in cluster["members"]])
        for cluster in run.clusters
        if any(viewer.teaches(submissions[key]) for key in cluster["members"])
    ]
    found, base = candidates(db, assignment.id), base_files(db, assignment.id)
    return RunDetailOut(
        **_run_out(run, found, base).model_dump(exclude={"notable"}),
        notable=_count_notable(db, user, [run.id]).get(run.id, 0),
        course_id=assignment.course_id, assignment_title=assignment.title,
        course_code=assignment.course.code, tool_version=run.tool_version,
        min_tokens=run.min_tokens, structure_version=run.structure_version,
        min_nodes=run.min_nodes, short_tokens=SHORT_TOKENS, has_base_code=bool(run.base_sha),
        has_levels=bool(run.levels_version),
        levels={name: levels.get(name, 0) for name in LEVELS},
        problems=problems, clusters=clusters,
        distribution=[counts.get(number, 0) for number in range(10)],
        groups=dict(zip(("similar", "identical", "short"), groups, strict=True)),
        sections=sorted({item.section.name for item in submissions.values() if item.section}),
    )


def _at_least(percent: int) -> ColumnElement[bool]:
    """วิธีใดวิธีหนึ่งก็พอ เพราะแต่ละวิธีมองข้ามคนละแบบ"""
    return or_(SimilarityResult.average >= percent, SimilarityResult.structure >= percent)


def list_pairs(
    db: Session, user: User, run_id: int, page: PageParams, *, group: str, minimum: int,
    section: str | None, review: str | None, sort: str,
) -> tuple[list[PairOut], int]:
    run = get_run(db, user, run_id)
    stmt, first, second = _visible_pairs(user, run.id)
    stmt = stmt.where(_group(group))
    # คู่ที่ JPlag อ่านไม่ออกจัดอันดับด้วยโครงสร้างแทน ไม่เช่นนั้นจะไม่มีใครเห็น
    measure = SimilarityResult.structure if sort == "structure" else func.coalesce(
        SimilarityResult.average, SimilarityResult.structure)
    if group == "similar" and minimum:
        stmt = stmt.where(_at_least(minimum))
    if section:
        named = select(Section.id).where(Section.name == section)
        stmt = stmt.where(or_(first.section_id.in_(named), second.section_id.in_(named)))
    if review:
        stmt = stmt.where(SimilarityResult.review == review)
    if sort == "level":
        # แต่ละระดับเรียงตามค่าสูงสุดของวิธีใดวิธีหนึ่ง
        stmt = stmt.order_by(
            by_level(),
            func.greatest(SimilarityResult.average, SimilarityResult.structure)
            .desc().nulls_last())
    orders = [measure.desc().nulls_last(),
              SimilarityResult.maximum.desc().nulls_last()]
    if sort == "maximum":
        orders.reverse()
    stmt = stmt.order_by(*orders, SimilarityResult.id).options(*(
        joinedload(side).joinedload(part)
        for side in (SimilarityResult.first, SimilarityResult.second)
        for part in (Submission.user, Submission.section)))
    items, total = paginate(db, stmt, page)
    viewer = Viewer.of(db, user)
    return [pair_out(item, viewer) for item in items], total


def pair_out(item: SimilarityResult, viewer: Viewer) -> PairOut:
    return PairOut(
        id=item.id, first=viewer.member(item.first), second=viewer.member(item.second),
        average=_number(item.average), maximum=_number(item.maximum),
        structure=_number(item.structure), structure_partial=item.structure_partial,
        is_identical=item.is_identical, is_short=item.is_short, is_partial=item.is_partial,
        level=item.level, review=item.review)


def _number(value: Any) -> float | None:
    return None if value is None else float(value)


# ---------- คู่เดียว ----------

def get_pair(db: Session, user: User, pair_id: int) -> SimilarityResult:
    pair = db.get(SimilarityResult, pair_id)
    if pair is None:
        raise NotFound
    get_run(db, user, pair.run_id)
    stmt, _, _ = _visible_pairs(user, pair.run_id)
    if db.scalar(stmt.where(SimilarityResult.id == pair_id)
                 .with_only_columns(literal(1))) is None:
        raise Forbidden
    return pair


def _signals(pair: SimilarityResult) -> SignalsOut | None:
    return pair.signals and SignalsOut(**pair.signals | {"functions": [
        dict(zip(("first", "first_line", "second", "second_line", "percent"), row, strict=True))
        for row in pair.signals["functions"]]})


def pair_detail(db: Session, user: User, pair_id: int) -> PairDetailOut:
    db.expire_all()
    pair = get_pair(db, user, pair_id)
    viewer, run = Viewer.of(db, user), pair.run
    db.scalars(select(Submission).where(Submission.id.in_([pair.first_id, pair.second_id]))
               .options(selectinload(Submission.files))).all()

    def side(submission: Submission) -> SideOut:
        shown = [file for file in submission.files
                 if any(file.path.lower().endswith(end) for end in SOURCES[run.language])]
        return SideOut(
            **viewer.member(submission).model_dump(), attempt=submission.attempt,
            submitted_at=submission.submitted_at,
            files=[SideFile(id=file.id, path=file.path, content=read_file(file).content)
                   for file in shown])

    return PairDetailOut(
        signals=_signals(pair),
        **pair_out(pair, viewer).model_dump(exclude={"first", "second"}),
        run=_run_out(run, candidates(db, run.assignment_id), base_files(db, run.assignment_id)),
        assignment_title=run.assignment.title,
        first=side(pair.first), second=side(pair.second),
        matches=[
            MatchOut(first_file=item.first_file_id, first_start=item.first_start,
                     first_end=item.first_end, second_file=item.second_file_id,
                     second_start=item.second_start, second_end=item.second_end,
                     tokens=item.tokens)
            for item in pair.details
        ],
        note=pair.note,
        reviewed_by=PersonOut.model_validate(pair.reviewer) if pair.reviewer else None,
        reviewed_at=pair.reviewed_at,
    )


def set_review(db: Session, user: User, pair_id: int, data: ReviewIn, ip: str) -> None:
    pair = get_pair(db, user, pair_id)
    before = pair.review
    pair.review, pair.note = data.review, data.note
    pair.reviewed_by, pair.reviewed_at = user.id, func.now()
    _record(db, Action.SIMILARITY_REVIEWED, user, pair.run.assignment, ip,
            submissions=[pair.first_id, pair.second_id], review_from=before, review_to=data.review)
    db.commit()


def _record(
    db: Session, action: Action, user: User, assignment: Assignment, ip: str, **detail: Any
) -> None:
    audit.record(
        db, action, ip=ip, actor_id=user.id,
        detail={"course": assignment.course.code, "assignment": assignment.title, **detail})
