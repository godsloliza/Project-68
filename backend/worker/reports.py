"""สร้างไฟล์รายงาน Excel สร้างที่นี่ ส่วน PDF แปลงจาก HTML ใน container ที่ไม่มีเครือข่าย"""
import io
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from html import escape

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.models import ReportExport
from app.schemas.ai_check import AiCheckRow
from app.schemas.report import ReportOut, ReportRow, SimilarityTotals, WorkTotals
from app.services import ai_checks, reports
from app.services.courses import NotFound
from app.services.reports import THAI_TIME
from worker.images import image
from worker.sandbox import MB, Sandbox, SandboxError, pack

PDF_SECONDS = 60.0
PDF_MEMORY_MB = 512

STATES = {"on_time": "ส่งตรงเวลา", "late": "ส่งช้า", "missing": "ขาดส่ง",
          "not_yet": "ยังไม่ถึงกำหนด"}
VERDICTS = {
    "queued": "รอตรวจ", "accepted": "ผ่านทุกชุด", "wrong_answer": "คำตอบไม่ตรง",
    "compile_error": "คอมไพล์ไม่ผ่าน", "runtime_error": "โปรแกรมหยุดผิดปกติ",
    "time_limit": "ใช้เวลาเกินกำหนด", "memory_limit": "หน่วยความจำเกินกำหนด",
    "output_limit": "พิมพ์ผลลัพธ์มากเกินไป", "system_error": "ระบบขัดข้อง",
}
COMPONENTS = {"tests": "ผลการทำงาน", "compile": "คอมไพล์ผ่าน",
              "structure": "โครงสร้างและแนวทาง", "quality": "คุณภาพโค้ด"}
AI_LEVELS = {"high": "คล้ายมาก", "some": "คล้ายบางส่วน", "low": "ไม่พบที่น่าสังเกต"}
AI_REVIEWS = {"new": "ยังไม่พิจารณา", "cleared": "ตรวจแล้วไม่พบปัญหา",
              "talk": "ควรคุยกับนักศึกษา"}
LANGUAGES = {"python": "Python", "c": "C", "cpp": "C++", "java": "Java", "csharp": "C#"}

type Value = str | int | float | datetime | None


@dataclass
class Column:
    name: str
    width: int  # ความกว้างใน Excel
    number: bool = False
    whole: bool = False  # คำเดียว ห้ามตัดขึ้นบรรทัดใหม่ใน PDF


@dataclass
class Table:
    title: str
    columns: list[Column]
    rows: list[list[Value]]
    # ตำแหน่งคอลัมน์ที่แสดงเป็นแท่งใน PDF เทียบกับ full หรือค่ามากที่สุด
    bar: int | None = None
    full: int | None = None


@dataclass
class Content:
    title: str
    about: list[str]
    totals: list[tuple[str, Value]]
    tables: list[Table]
    section_ids: list[int] = field(default_factory=list)
    created: datetime = field(default_factory=lambda: datetime.now(THAI_TIME))


# ---------- รวบรวมตัวเลข ----------

def gather(db: Session, item: ReportExport) -> Content:
    """ใช้สิทธิ์ปัจจุบันของผู้ขอ ถ้าสิทธิ์หายไปแล้วจะเกิด Forbidden หรือ NotFound"""
    if item.assignment_id is None:
        return _mine(db, item)
    report = reports.report(db, item.user, item.assignment_id, item.section_id)
    rows, _ = reports.rows(db, item.user, item.assignment_id, item.section_id)
    if not report.sections:
        raise NotFound
    sections = [section for section in report.sections
                if item.section_id in (None, section.id)]
    content = _assignment(report, rows, sections)
    if checks := ai_checks.for_report(db, item.user, item.assignment_id, item.section_id):
        content.tables.append(_ai(checks))
    return content


def _assignment(report: ReportOut, rows: list[ReportRow], sections: list) -> Content:
    t = report.totals
    return Content(
        title=f"รายงานคะแนน {report.assignment_title}",
        about=[_course(report.course_code, report.course_name),
               "กลุ่ม " + ", ".join(f"{item.name} ({item.term})" for item in sections)],
        totals=[*_counts(t, "นักศึกษา"), ("คะแนนเฉลี่ย", report.average),
                ("คะแนนเต็ม", report.max_score)],
        tables=[
            Table("คะแนนรายคน", [
                Column("รหัสนักศึกษา", 16), Column("ชื่อ", 30), Column("กลุ่ม", 12),
                Column("การส่ง", 12), Column("ครั้งที่", 8, True), Column("เวลาที่ส่ง", 18),
                Column("ภาษา", 10, whole=True), Column("ผลตรวจ", 22), Column("คะแนน", 10, True),
            ], [[
                row.student.student_code, row.student.full_name, row.section_name,
                STATES[row.state], row.attempts or None, _local(row.submitted_at),
                LANGUAGES.get(row.language), VERDICTS.get(row.status), row.score,
            ] for row in rows]),
            *_components(report, rows),
            Table("ผลของแต่ละชุดทดสอบ", [
                Column("ชุดที่", 10, True), Column("ชนิด", 14), Column("น้ำหนัก", 10, True),
                Column("ผ่าน (คน)", 12, True), Column("ตรวจแล้ว (คน)", 14, True),
                Column("ผ่าน (%)", 12, True),
            ], [[
                case.position, "ซ่อน" if case.is_hidden else "เปิดเผย", case.weight, case.passed,
                case.total, round(case.passed * 100 / case.total, 1) if case.total else None,
            ] for case in report.cases], bar=5, full=100),
            Table("การกระจายของคะแนน", [
                Column("ช่วงคะแนน (% ของคะแนนเต็ม)", 28), Column("จำนวนคน", 12, True),
            ], [[f"{n * 10}–{100 if n == 9 else n * 10 + 9}",
                 count] for n, count in enumerate(report.distribution)], bar=1),
            _similarity(report.similarity),
        ],
        section_ids=[item.id for item in sections],
    )


def _components(report: ReportOut, rows: list[ReportRow]) -> list[Table]:
    """เฉพาะงานที่ใช้เกณฑ์แยกด้าน งานอื่นรายงานเหมือนเดิม"""
    graded = [row for row in rows if row.components is not None]
    if not graded:
        return []
    keys = [key for key in COMPONENTS if any(key in row.components for row in graded)]
    return [
        Table("คะแนนแยกเกณฑ์", [
            Column("รหัสนักศึกษา", 16), Column("ชื่อ", 30),
            *(Column(COMPONENTS[key], 16, True) for key in keys),
            Column("ถูกหัก", 10, True), Column("คะแนนสุทธิ", 12, True),
        ], [[
            row.student.student_code, row.student.full_name,
            *(row.components.get(key) for key in keys), row.deducted, row.score,
        ] for row in graded]),
        Table("ค่าเฉลี่ยของแต่ละเกณฑ์", [
            Column("เกณฑ์", 28), Column("น้ำหนัก", 10, True), Column("ตรวจแล้ว (คน)", 14, True),
            Column("ทำได้ (%)", 12, True),
        ], [[COMPONENTS[item.key], item.weight, item.count, item.percent]
            for item in report.components], bar=3, full=100),
    ]


def _similarity(item: SimilarityTotals) -> Table:
    columns = [Column("ความคล้ายของโค้ด (ใช้ประกอบการพิจารณา ไม่มีผลต่อคะแนน)", 60),
               Column("จำนวนคู่", 12, True)]
    if not item.runs:
        return Table("ความคล้าย", columns, [["ยังไม่ได้วิเคราะห์", None]])
    return Table("ความคล้าย", columns, [
        [f"คล้ายกันตั้งแต่ {item.high_percent}% (ลำดับคำสั่งหรือโครงสร้าง)", item.pairs],
        ["ในจำนวนนี้ อาจารย์ยังไม่พิจารณา", item.unreviewed],
        ["ไฟล์เหมือนกันทุกตัวอักษร", item.identical],
        ["อาจารย์เห็นว่าควรคุยเพิ่มเติม", item.suspected],
    ])


def _ai(checks: list[AiCheckRow]) -> Table:
    rated = any(row.level for row in checks)  # ไม่มีตัวประเมินที่ผ่านเกณฑ์ก็ไม่มีคอลัมน์ว่าง
    return Table("การใช้ AI", [
        Column("รหัสนักศึกษา", 16), Column("ชื่อ", 28), Column("ภาษา", 10, whole=True),
        *([Column("ค่าประมาณ", 22)] if rated else []),
        Column("ข้อความจากการคุยกับ AI (ไม่ใช่หลักฐาน ไม่มีผลต่อคะแนน)", 26),
        Column("สไตล์เทียบกับงานก่อนหน้า", 44), Column("การพิจารณา", 22),
    ], [[
        row.student.student_code, row.student.full_name, LANGUAGES[row.language],
        *([f"{AI_LEVELS[row.level]} {round(row.percent)}%" if row.level else None]
          if rated else []),
        f"พบ {row.traces} แห่ง" if row.traces
        else "อ่านโค้ดได้ไม่ครบ" if row.outcome == "unparsable" else "ไม่พบ",
        _style(row), AI_REVIEWS[row.review],
    ] for row in checks])


def _style(row: AiCheckRow) -> str:
    """ข้อความเดียวกับ styleText ใน frontend/src/ai.ts"""
    style, language = row.style, LANGUAGES[row.language]
    match style.state:
        case "changed":
            return f"ต่างจากงานก่อนหน้า {style.usable} งาน ใน {len(style.changes)} ลักษณะ"
        case "same":
            return f"ไม่ต่างอย่างชัดเจนจากงานก่อนหน้า {style.usable} งาน"
        case "unread":
            why = ("อ่านโค้ดได้ไม่ครบ" if row.outcome == "unparsable" else "โค้ดสั้นเกินไป")
        case "few":
            had = f"มี {style.sent} งาน" if style.sent else "ยังไม่มี"
            why = f"งานก่อนหน้าภาษา {language} {had} ต้องมี 3 งาน"
        case "waiting":
            why = "กำลังตรวจงานก่อนหน้า"
        case "unchecked":
            why = f"งานก่อนหน้ายังไม่ได้ตรวจ {style.unchecked} งาน"
        case _:
            why = f"งานก่อนหน้าที่ยาวพอมี {style.usable} งาน ต้องมี 3 งาน"
    return f"ยังเทียบไม่ได้: {why}"


def _mine(db: Session, item: ReportExport) -> Content:
    user, report = item.user, reports.mine(db, item.user)
    return Content(
        title="ผลการส่งงานของฉัน",
        about=[" ".join(filter(None, (user.student_code, user.full_name)))],
        totals=_counts(report.totals, "งานทั้งหมด"),
        tables=[Table("ผลรายงาน", [
            Column("วิชา", 14), Column("งาน", 34), Column("กำหนดส่ง", 18), Column("การส่ง", 12),
            Column("ครั้งที่", 8, True), Column("เวลาที่ส่ง", 18), Column("ผลตรวจ", 22),
            Column("คะแนน", 10, True), Column("เต็ม", 10, True),
        ], [[
            row.course_code, row.title, _local(row.due_at), STATES[row.state],
            row.attempts or None, _local(row.submitted_at), VERDICTS.get(row.status), row.score,
            row.max_score,
        ] for row in report.items])],
    )


def _counts(t: WorkTotals, everything: str) -> list[tuple[str, Value]]:
    return [(everything, t.expected), ("ส่งแล้ว", t.submitted), ("ส่งช้า", t.late),
            ("ขาดส่ง (เลยกำหนด)", t.missing),
            ("ยังไม่ส่ง (ยังไม่ถึงกำหนด)", t.not_yet), ("ผ่านทุกชุดทดสอบ", t.passed),
            ("ยังไม่ผ่านทุกชุด", t.failed), ("รอตรวจ", t.waiting)]


def _local(value: datetime | None) -> datetime | None:
    return value and value.astimezone(THAI_TIME).replace(tzinfo=None, microsecond=0)


def _course(code: str, name: str) -> str:
    """ข้อมูลตัวอย่างขึ้นต้นทั้งรหัสและชื่อด้วยคำเดียวกัน แสดงคำนั้นครั้งเดียว"""
    return f"{code} {name.removeprefix(code.split(' ')[0] + ': ')}"


# ---------- เขียนไฟล์ ----------

def render(content: Content, kind: str, *, labels: tuple[str, ...] = (),
           cancelled: Callable[[], bool] = lambda: False) -> bytes:
    return to_xlsx(content) if kind == "xlsx" else to_pdf(content, labels, cancelled)


def to_xlsx(content: Content) -> bytes:
    book = Workbook()
    summary = book.active
    summary.title = "สรุป"
    for line in ([content.title], *([text] for text in content.about),
                 ["สร้างเมื่อ (เวลาไทย)", _local(content.created)], [], *content.totals):
        _append(summary, line)
    summary["A1"].font = Font(bold=True, size=14)
    summary.column_dimensions["A"].width = 26
    summary.column_dimensions["B"].width = 20
    # ตารางหลักอยู่แผ่นแรก
    for table in content.tables:
        sheet = book.create_sheet(table.title[:31])
        _append(sheet, [column.name for column in table.columns])
        for row in table.rows:
            _append(sheet, row)
        for number, column in enumerate(table.columns, 1):
            head = sheet.cell(1, number)
            head.font = Font(bold=True)
            head.fill = PatternFill("solid", fgColor="E3EEE9")
            head.alignment = Alignment(
                horizontal="right" if column.number else "left", vertical="center",
                wrap_text=True)
            sheet.column_dimensions[get_column_letter(number)].width = column.width
        sheet.freeze_panes = "A2"
        sheet.print_title_rows = "1:1"
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        if table.rows:
            sheet.auto_filter.ref = sheet.dimensions
    book.move_sheet(book.worksheets[1], -1)
    book.active = 0
    for sheet in book.worksheets[1:]:
        sheet.sheet_view.tabSelected = False
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _append(sheet, values: Iterable[Value]) -> None:
    row = sheet.max_row + 1 if sheet.max_row > 1 or sheet["A1"].value is not None else 1
    for number, value in enumerate(values, 1):
        if value is None:
            continue
        cell = sheet.cell(row, number)
        if isinstance(value, str):
            # เก็บเป็นข้อความเสมอ ชื่อที่ขึ้นต้นด้วย = + - @ จึงไม่กลายเป็นสูตร แม้มีคนแก้เซลล์หรือบันทึกต่อ
            cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
            cell.data_type = "s"
            cell.quotePrefix = value.startswith(("=", "+", "-", "@", "\t", "\r"))
        else:
            cell.value = value
            if isinstance(value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm"
            elif isinstance(value, float):
                cell.number_format = "0.00"
    if not values:
        sheet.cell(row, 1, " ")


def to_html(content: Content) -> str:
    totals = content.totals
    cells = [f"<td><b>{_text(value)}</b>{escape(name)}</td>" for name, value in totals]
    width = 5 if len(cells) > 8 else 4
    lines = "".join(f"<tr>{''.join(cells[start:start + width])}</tr>"
                    for start in range(0, len(cells), width))
    about = "".join(f"<p class=about>{escape(line)}</p>" for line in (
        *content.about, f"สร้างเมื่อ {_text(_local(content.created))} (เวลาไทย)"))
    return (
        '<!doctype html><html lang="th"><head><meta charset="utf-8">'
        f"<title>{escape(content.title)}</title></head><body><h1>{escape(content.title)}</h1>"
        f"{about}<table class=totals>{lines}</table>"
        + "".join(map(_table_html, content.tables)) + "</body></html>")


def _table_html(table: Table) -> str:
    def cells(tag: str, values: Iterable[str]) -> str:
        return "".join(
            f'<{tag}{" class=n" if column.number else ""}'
            f'{' style="white-space:nowrap"' if column.whole else ""}>{value}</{tag}>'
            for column, value in zip(table.columns, values, strict=True))

    top = 0
    if table.bar is not None:
        top = table.full or max((row[table.bar] or 0 for row in table.rows), default=0)
    body = []
    for row in table.rows:
        line = cells("td", map(_text, row))
        if table.bar is not None:
            share = (row[table.bar] or 0) * 100 / top if top else 0
            line += f'<td class=chart><div class=bar style="width:{share:.1f}%"></div></td>'
        body.append(f"<tr>{line}</tr>")
    head = cells("th", (escape(column.name) for column in table.columns))
    head += "<th class=chart></th>" if table.bar is not None else ""
    return (f"<h2>{escape(table.title)}</h2><table><thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table>")


def _text(value: Value) -> str:
    if value is None:
        return "-"
    if isinstance(value, datetime):
        return f"{value:%d/%m}/{value.year + 543} {value:%H:%M}"
    if isinstance(value, float):
        return f"{value:.2f}".removesuffix(".00")
    return escape(str(value))


def to_pdf(content: Content, labels: tuple[str, ...], cancelled: Callable[[], bool]) -> bytes:
    box = Sandbox(
        image("report"), ["python", "/opt/oj/render.py"],
        pack({"report.html": to_html(content).encode()}), seconds=PDF_SECONDS,
        memory_mb=PDF_MEMORY_MB, result="report.pdf", labels=labels, result_limit=32 * MB)
    try:
        ran = box.run(cancelled=cancelled)
    finally:
        box.close()
    if ran.exit_code != 0 or not ran.stdout.startswith(b"%PDF-"):
        raise SandboxError(f"pdf: {ran.stderr[-300:].decode(errors='replace')}")
    return ran.stdout
