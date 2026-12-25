from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, StringConstraints

from app.schemas.assignment import FileOut, Language
from app.schemas.common import InputModel
from app.schemas.course import PersonOut, StudentOut

Review = Literal["new", "cleared", "suspected"]
RunStatus = Literal["queued", "running", "done", "failed"]
Group = Literal["similar", "identical", "short", "notable", "all", "check", "some", "basic", "none"]
Level = Literal["check", "some", "basic", "none"]
MemberState = Literal["ok", "partial", "short", "unparsable", "too_large"]


class SimilarityIn(InputModel):
    language: Language


class ReviewIn(InputModel):
    review: Review
    note: Annotated[str, StringConstraints(max_length=2000, strip_whitespace=True)] = ""


class RunOut(BaseModel):
    id: int
    assignment_id: int
    language: Language
    status: RunStatus
    # base_code / timeout / system
    error: str | None
    automatic: bool
    created_by: PersonOut | None
    created_at: AwareDatetime
    finished_at: AwareDatetime | None
    submissions: int
    # มีการส่งหรือโค้ดตั้งต้นที่ใหม่กว่าผลนี้
    outdated: bool
    notable: int | None = None  # คู่ที่ควรดู เฉพาะผลที่เสร็จแล้ว ไม่มีค่าในหน้าคู่เดียว


class LanguageOut(BaseModel):
    language: Language
    submissions: int
    base_files: list[FileOut]


class SimilarityOut(BaseModel):
    can_edit: bool
    languages: list[LanguageOut]
    runs: list[RunOut]


class MemberOut(BaseModel):
    """การส่งหนึ่งชุด ถ้าอยู่นอกกลุ่มที่สอน บอกเพียงชื่อกลุ่ม"""

    submission_id: int | None
    student: StudentOut | None
    section_name: str | None


class ProblemOut(MemberOut):
    state: MemberState  # ของ JPlag
    structure: MemberState | None  # ว่างเมื่อไม่ได้เทียบโครงสร้าง


class ClusterOut(BaseModel):
    average: float
    members: list[MemberOut]


class RunDetailOut(RunOut):
    course_id: int
    assignment_title: str
    course_code: str
    tool_version: str
    min_tokens: int
    structure_version: str
    min_nodes: int
    short_tokens: int
    has_base_code: bool
    has_levels: bool  # ผลเก่ายังไม่มีระดับ
    levels: dict[Level, int]  # จำนวนคู่ที่ผู้ดูเห็นได้ในแต่ละระดับ
    problems: list[ProblemOut]
    clusters: list[ClusterOut]
    # จำนวนคู่ในแต่ละช่วงของค่าเฉลี่ยจาก JPlag 0-10, 10-20, ... 90-100
    distribution: list[int]
    groups: dict[Group, int]
    sections: list[str]


class PairOut(BaseModel):
    id: int
    first: MemberOut
    second: MemberOut
    average: float | None
    maximum: float | None
    structure: float | None
    structure_partial: bool
    is_identical: bool
    is_short: bool
    is_partial: bool
    level: Level | None
    review: Review


# unrated คือผลที่วิเคราะห์ก่อนมีการจัดระดับ และคล้ายถึงเกณฑ์เดิม
FoundLevel = Literal["check", "some", "unrated", "basic", "none"]


class SideFile(BaseModel):
    id: int
    path: str
    content: str


class SideOut(MemberOut):
    attempt: int
    submitted_at: AwareDatetime
    files: list[SideFile]


class MatchOut(BaseModel):
    first_file: int
    first_start: int
    first_end: int
    second_file: int
    second_start: int
    second_end: int
    tokens: int


class FunctionPair(BaseModel):
    first: str
    first_line: int
    second: str
    second_line: int
    percent: int


class SignalsOut(BaseModel):
    """เหตุผลของระดับ ทุกค่าอธิบายได้และย้อนดูในโค้ดได้"""

    statements: float  # ร้อยละของคำสั่งที่เหมือนกันเมื่อไม่ดูชื่อ ไม่นับที่คนส่วนใหญ่เขียน
    statements_all: float  # แบบเดียวกันแต่นับทุกคำสั่ง
    shared: int
    flow: float
    adjusted: float | None  # โครงสร้างที่ตรงกันเมื่อไม่นับที่คนส่วนใหญ่เขียน
    functions: list[FunctionPair]
    names: list[str]
    comments: list[str]
    shown: Literal["token", "structure", "statements"]  # ที่มาของส่วนที่ระบายสี


class FoundPair(PairOut):
    """คู่หนึ่งในหน้ารวมทุกงาน"""

    language: Language
    assignment_id: int
    assignment_title: str
    course_code: str
    course_name: str
    signals: SignalsOut | None


class FoundIn(BaseModel):
    """จำนวนคู่ของงานหนึ่งในแต่ละระดับ เท่าที่ผู้ดูเห็น"""

    assignment_id: int
    title: str
    course_id: int
    course_code: str
    course_name: str
    levels: dict[FoundLevel, int]


class FoundSummary(BaseModel):
    runs: int  # ศูนย์แปลว่ายังไม่เคยวิเคราะห์ ไม่ใช่ไม่พบ
    high_percent: int
    assignments: list[FoundIn]


class PairDetailOut(PairOut):
    signals: SignalsOut | None
    run: RunOut
    assignment_title: str
    first: SideOut
    second: SideOut
    matches: list[MatchOut]
    note: str
    reviewed_by: PersonOut | None
    reviewed_at: AwareDatetime | None
