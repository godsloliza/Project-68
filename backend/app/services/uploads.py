"""ตรวจไฟล์ที่นักศึกษาส่ง ทุกอย่างที่นี่ถือว่าไม่น่าเชื่อถือและไม่มีการรันไฟล์ใด"""
import re
import stat
import unicodedata
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO

from app.services import entry

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # ขนาดที่ส่งเข้ามา
MAX_TOTAL_BYTES = 20 * 1024 * 1024  # ขนาดรวมหลังแตก ZIP
MAX_FILES = 100
MAX_PATH = 200
CHUNK = 64 * 1024

SOURCES = {
    "python": {".py"},
    "c": {".c", ".h"},
    "cpp": {".cpp", ".cc", ".cxx", ".h", ".hpp", ".hh"},
    "java": {".java"},
    "csharp": {".cs"},
}
HEADERS = {".h", ".hpp", ".hh"}
EXTRAS = {".txt", ".md", ".csv"}  # ไฟล์ประกอบที่แนบมาได้
ARCHIVE_STARTS = (b"PK\x03\x04", b"PK\x05\x06", b"\x1f\x8b", b"7z\xbc\xaf\x27\x1c", b"Rar!",
                  b"\xfd7zXZ", b"BZh")
JUNK = re.compile(r"(^|/)(__MACOSX(/|$)|\.DS_Store$|Thumbs\.db$)")
FORBIDDEN = re.compile(r'[\x00-\x1f\x7f<>:"|?*\\]')


class BadUpload(Exception):
    """ข้อความแสดงให้ผู้ใช้ได้"""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class SourceFile:
    path: str
    content: bytes


def collect(
    language: str, uploads: list[tuple[str, BinaryIO]], *, complete: bool = True
) -> list[SourceFile]:
    """แปลงไฟล์ที่อัปโหลดเป็นรายการไฟล์ที่ผ่านการตรวจแล้ว complete คือต้องเป็นโปรแกรมที่รันได้"""
    if not uploads:
        raise BadUpload("กรุณาเลือกไฟล์หรือเขียนโค้ดก่อนส่ง")
    archives = [stream for name, stream in uploads if name.lower().endswith(".zip")]
    if archives and len(uploads) > 1:
        raise BadUpload("ส่ง ZIP ได้ครั้งละหนึ่งไฟล์ และห้ามปนกับไฟล์อื่น")
    if archives:
        files = _read_zip(archives[0])
    else:
        files = []
        total = 0
        for name, stream in uploads:
            path = clean_path(name)
            content = _read(stream, path, MAX_TOTAL_BYTES - total)
            total += len(content)
            files.append(SourceFile(path, content))
    _check_files(language, files)
    if complete:
        try:
            entry.sources(language, [file.path for file in files])
        except entry.NoEntry as error:
            raise BadUpload(str(error)) from None
    return files


def clean_path(name: str) -> str:
    path = unicodedata.normalize("NFC", name)
    parts = path.split("/")
    if (
        FORBIDDEN.search(path)
        or len(path) > MAX_PATH
        or any(part in ("", ".", "..") or part != part.strip() for part in parts)
    ):
        raise BadUpload(f"ชื่อไฟล์ใช้ไม่ได้: {_shown(name)}")
    return path


def _shown(name: str) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", "?", name)[:80]


def _read_zip(stream: BinaryIO) -> list[SourceFile]:
    try:
        with zipfile.ZipFile(stream) as archive:
            return _extract(archive)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, NotImplementedError,
            RuntimeError, ValueError, OSError):
        raise BadUpload("เปิดไฟล์ ZIP ไม่ได้ ไฟล์อาจเสียหาย") from None


def _extract(archive: zipfile.ZipFile) -> list[SourceFile]:
    entries = [
        info for info in archive.infolist()
        if not info.is_dir() and not JUNK.search(info.filename)
    ]
    if len(entries) > MAX_FILES:
        raise BadUpload(f"ZIP มีไฟล์เกิน {MAX_FILES} ไฟล์")
    files: list[SourceFile] = []
    total = 0
    for info in entries:
        # orig_filename คือชื่อในไฟล์จริง ก่อน Python แปลง \\ เป็น / บน Windows
        path = clean_path(info.orig_filename)
        mode = info.external_attr >> 16
        if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
            raise BadUpload(f"ZIP มีลิงก์หรือไฟล์ชนิดพิเศษ: {_shown(path)}")
        if info.flag_bits & 0x41:
            raise BadUpload("ZIP ตั้งรหัสผ่านไว้ กรุณาบีบอัดใหม่โดยไม่ใส่รหัสผ่าน")
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise BadUpload("ZIP ใช้วิธีบีบอัดที่ไม่รองรับ กรุณาบีบอัดใหม่แบบ ZIP ปกติ")
        with archive.open(info) as source:
            content = _read(source, path, MAX_TOTAL_BYTES - total)
        total += len(content)
        files.append(SourceFile(path, content))
    return files


def _read(stream: BinaryIO, path: str, remaining: int) -> bytes:
    """นับไบต์ที่อ่านได้จริง ไม่เชื่อขนาดที่ header บอก"""
    content = bytearray()
    while chunk := stream.read(CHUNK):
        content += chunk
        if len(content) > remaining:
            raise BadUpload(f"ไฟล์รวมกันใหญ่เกิน {MAX_TOTAL_BYTES // 1024 // 1024} MB", 413)
    if bytes(content[:8]).startswith(ARCHIVE_STARTS):
        raise BadUpload(f"มีไฟล์บีบอัดซ้อนอยู่: {_shown(path)}")
    return bytes(content)


def _check_files(language: str, files: list[SourceFile]) -> None:
    if len({file.path.casefold() for file in files}) != len(files):
        raise BadUpload("มีไฟล์ชื่อซ้ำกัน")
    allowed = SOURCES[language]
    has_code = False
    for file in files:
        extension = PurePosixPath(file.path).suffix.lower()
        if extension not in allowed | EXTRAS:
            names = " ".join(sorted(allowed | EXTRAS))
            raise BadUpload(f"{_shown(file.path)} ไม่ตรงกับภาษาที่เลือก ใช้ได้เฉพาะ {names}")
        try:
            text = file.content.decode("utf-8")
        except UnicodeDecodeError:
            text = "\x00"
        if "\x00" in text:
            raise BadUpload(f"{_shown(file.path)} ไม่ใช่ไฟล์ข้อความ UTF-8")
        if extension in allowed - HEADERS and text.strip():
            has_code = True
    if not has_code:
        raise BadUpload("ไม่พบโค้ดของภาษาที่เลือก")
