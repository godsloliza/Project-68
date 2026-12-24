"""กติกาว่าโปรแกรมเริ่มจากไฟล์ใด ใช้ทั้งตอนรับไฟล์และตอนตรวจ"""
from collections.abc import Iterable
from pathlib import PurePosixPath

COMPILED = {"c": {".c"}, "cpp": {".cpp", ".cc", ".cxx"}, "java": {".java"}, "csharp": {".cs"}}
RULES = {
    "python": "ไฟล์เดียวใช้ชื่อใดก็ได้ หลายไฟล์ต้องมี main.py เป็นไฟล์เริ่ม",
    "c": "คอมไพล์ไฟล์ .c ทุกไฟล์รวมกัน และต้องมีฟังก์ชัน main เพียงที่เดียว",
    "cpp": "คอมไพล์ไฟล์ .cpp .cc .cxx ทุกไฟล์รวมกัน และต้องมีฟังก์ชัน main เพียงที่เดียว",
    "java": "ต้องมีคลาสที่มี main เพียงคลาสเดียว หรือตั้งชื่อคลาสเริ่มว่า Main ใช้ package ได้ "
            "และคลาสที่เป็น public ต้องชื่อตรงกับชื่อไฟล์",
    "csharp": "เขียนคำสั่งไว้นอกคลาสได้หนึ่งไฟล์ หรือมีเมธอด Main เพียงที่เดียว",
}


class NoEntry(Exception):
    """ข้อความแสดงให้ผู้ใช้ได้"""


def root_folder(paths: Iterable[str]) -> str:
    """ZIP มักมีโฟลเดอร์เดียวครอบทุกไฟล์ ให้ถือโฟลเดอร์นั้นเป็นจุดเริ่ม"""
    tops = {path.split("/")[0] if "/" in path else "" for path in paths}
    return tops.pop() + "/" if len(tops) == 1 and "" not in tops else ""


def _suffix(path: str) -> str:
    return PurePosixPath(path).suffix.lower()


def sources(language: str, paths: list[str]) -> list[str]:
    """Python คืนไฟล์เริ่มเพียงไฟล์เดียว ภาษาอื่นคืนทุกไฟล์ที่ต้องคอมไพล์"""
    if language == "python":
        scripts = [path for path in paths if _suffix(path) == ".py"]
        if len(scripts) == 1:
            return scripts
        main = root_folder(paths) + "main.py"
        if main in scripts:
            return [main]
        raise NoEntry("มีไฟล์ .py หลายไฟล์แต่ไม่พบ main.py กรุณาตั้งชื่อไฟล์เริ่มเป็น main.py")
    return sorted(path for path in paths if _suffix(path) in COMPILED[language])
