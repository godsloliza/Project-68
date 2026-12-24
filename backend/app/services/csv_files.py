"""อ่านและเขียน CSV ที่ใช้กับ Excel ได้"""
import csv
import io
from collections.abc import Iterable, Sequence

FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r", "\n")


class BadFile(Exception):
    """ไฟล์ใช้ไม่ได้ทั้งไฟล์ ข้อความแสดงให้ผู้ใช้ได้"""


def safe_cell(value: object) -> str:
    """กัน Excel รันข้อความในช่องเป็นสูตร"""
    text = "" if value is None else str(value)
    return f"'{text}" if text.lstrip(" ").startswith(FORMULA_STARTS) else text


def write(header: Sequence[str], rows: Iterable[Sequence[object]]) -> bytes:
    """ทุก CSV ที่ระบบสร้างต้องผ่านฟังก์ชันนี้ มี BOM เพื่อให้ Excel อ่านภาษาไทยถูก"""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows([safe_cell(cell) for cell in row] for row in rows)
    return out.getvalue().encode("utf-8-sig")


def read(
    data: bytes, required: set[str], optional: set[str], max_rows: int
) -> list[tuple[int, dict[str, str]]]:
    """คืน (เลขบรรทัดในไฟล์, ข้อมูล) โดยข้ามบรรทัดว่าง"""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BadFile(
            "ไฟล์ไม่ใช่ UTF-8 ใน Excel ให้บันทึกเป็นชนิด CSV UTF-8 (Comma delimited)"
        ) from None
    if "\x00" in text:
        raise BadFile("ไฟล์นี้ไม่ใช่ไฟล์ CSV")
    first_line = text.lstrip("\r\n").split("\n", 1)[0]
    # Excel บางภาษาคั่นด้วย ; หรือ tab
    delimiter = next((d for d in ",;\t" if d in first_line), ",")
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    rows: list[tuple[int, dict[str, str]]] = []
    header: list[str] | None = None
    try:
        for cells in reader:
            cells = [cell.strip() for cell in cells]
            if not any(cells):
                continue
            if header is None:
                header = _header(cells, required, optional)
                continue
            if any(cells[len(header):]):
                raise BadFile(f"บรรทัด {reader.line_num} มีจำนวนช่องมากกว่าหัวตาราง")
            if len(rows) == max_rows:
                raise BadFile(f"นำเข้าได้ครั้งละไม่เกิน {max_rows} คน กรุณาแบ่งไฟล์")
            cells += [""] * (len(header) - len(cells))
            row = {name: cell for name, cell in zip(header, cells, strict=False) if name}
            rows.append((reader.line_num, row))
    except csv.Error:
        raise BadFile(f"อ่านบรรทัด {reader.line_num} ไม่ได้ ตรวจเครื่องหมายคำพูดในไฟล์") from None
    if header is None or not rows:
        raise BadFile("ไม่มีรายชื่อในไฟล์")
    return rows


def _header(cells: list[str], required: set[str], optional: set[str]) -> list[str]:
    names = [cell.lower() for cell in cells]
    while names and not names[-1]:
        names.pop()
    missing = required - set(names)
    unknown = set(names) - required - optional
    if missing:
        raise BadFile(f"หัวตารางขาดคอลัมน์ {', '.join(sorted(missing))}")
    if unknown or len(names) != len(set(names)):
        allowed = ", ".join(sorted(required | optional))
        raise BadFile(f"หัวตารางใช้ได้เฉพาะ {allowed} และห้ามซ้ำกัน")
    return names
