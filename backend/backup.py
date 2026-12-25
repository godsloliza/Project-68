"""สำรองและกู้คืนฐานข้อมูลคู่กับไฟล์ที่ส่ง ไม่ต้องติดตั้งอะไรเพิ่มนอกจาก Docker

    python backup.py save                       สำรองระบบในเครื่องพัฒนา
    python backup.py save --prod                สำรองชุดใช้งานจริง (deploy/compose.yml)
    python backup.py check <โฟลเดอร์>            ตรวจว่าไฟล์สำรองครบและไม่เสีย
    python backup.py restore <โฟลเดอร์>          กู้ลงฐานข้อมูลและโฟลเดอร์ใหม่ ไม่ทับของเดิม
    python backup.py restore <โฟลเดอร์> --prod   กู้ลงชุดใช้งานจริงที่ยังว่างอยู่

ไฟล์สำรองมีข้อมูลส่วนตัวและโค้ดของนักศึกษา ให้เก็บในที่ที่จำกัดคนเข้าถึง
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"judge-\d{8}-\d{6}")
# ทุกตารางที่บอกทั้งชื่อไฟล์และ sha256 ตารางที่เพิ่มภายหลังจึงถูกตรวจด้วยเสมอ
TABLES_SQL = ("select table_name from information_schema.columns where table_schema = 'public' "
              "and column_name in ('storage_name', 'sha256') group by 1 having count(*) = 2")


class Failed(Exception):
    pass


def run(command: list[str], *, stdin=None, stdout=subprocess.PIPE) -> bytes:
    done = subprocess.run(command, stdin=stdin, stdout=stdout, stderr=subprocess.PIPE, cwd=ROOT)
    if done.returncode:
        raise Failed(done.stderr.decode(errors="replace").strip()[-600:])
    return done.stdout or b""


class Stack:
    """ที่อยู่ของฐานข้อมูลและไฟล์ในแต่ละชุด"""

    database = "judge"

    def __init__(self, prod: bool, compose: str | None = None):
        self.prod = prod
        env = ["--env-file", "deploy/.env"] if prod else []
        file = compose or ("deploy/compose.yml" if prod else "docker-compose.yml")
        self.compose = ["docker", "compose", "-f", file, *env]

    def db(self, *command: str, **options) -> bytes:
        return run([*self.compose, "exec", "-T", "db", *command], **options)

    def sql(self, statement: str, database: str | None = None) -> str:
        return self.db("psql", "-qAtX", "-v", "ON_ERROR_STOP=1", "-U", "judge",
                       "-d", database or self.database, "-c", statement).decode().strip()

    def files(self, *command: str, **options) -> bytes:
        """คำสั่งใน container ที่เห็นไฟล์ของชุดใช้งานจริง"""
        return run([*self.compose, "run", "--rm", "--no-deps", "-T", "api", *command], **options)


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def contents(folder: Path) -> dict[str, str]:
    return {path.relative_to(folder).as_posix(): digest(path)
            for path in sorted(folder.rglob("*")) if path.is_file()}


def save(stack: Stack, to: Path, storage: Path, keep: int | None) -> Path:
    target = to / f"judge-{datetime.now():%Y%m%d-%H%M%S}"
    part = target.with_name(target.name + ".part")  # ชื่อจริงมีเฉพาะชุดที่ครบแล้ว
    (part / "storage").mkdir(parents=True)
    # ฐานข้อมูลก่อนไฟล์เสมอ: ไฟล์ถูกเขียนก่อนบันทึก ทุกไฟล์ที่ฐานข้อมูลอ้างถึงจึงมีอยู่แล้ว
    with (part / "database.dump").open("wb") as file:
        stack.db("pg_dump", "-Fc", "-U", "judge", stack.database, stdout=file)
    if stack.prod:
        with tempfile.TemporaryFile() as archive:
            stack.files("tar", "-C", "/data", "-cf", "-", ".", stdout=archive)
            archive.seek(0)
            with tarfile.open(fileobj=archive) as tar:
                tar.extractall(part / "storage", filter="data")
    elif storage.is_dir():
        shutil.copytree(storage, part / "storage", dirs_exist_ok=True)
    manifest = {"version": stack.sql("select version_num from alembic_version"),
                "files": contents(part)}
    (part / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    part.rename(target)
    check(target)
    print(f"สำรองแล้วที่ {target}")
    if keep:
        for old in sorted(path for path in to.iterdir() if NAME.fullmatch(path.name)
                          and (path / "manifest.json").is_file())[:-keep]:
            shutil.rmtree(old)
            print(f"ลบชุดเก่า {old.name}")
    return target


def check(folder: Path) -> dict:
    try:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Failed("ไม่ใช่โฟลเดอร์สำรองที่สมบูรณ์ (อ่าน manifest.json ไม่ได้)") from None
    found = contents(folder)
    found.pop("manifest.json")
    if found != manifest["files"]:
        wrong = {name for name, _ in found.items() ^ manifest["files"].items()}
        raise Failed(f"ไฟล์สำรองขาดหรือถูกแก้ {len(wrong)} ไฟล์ เช่น {sorted(wrong)[0]}")
    return manifest


def restore(stack: Stack, folder: Path, database: str, storage: Path) -> None:
    check(folder)
    if stack.prod:
        database = "judge"
        if stack.sql("select count(*) from pg_tables where schemaname = 'public'") != "0":
            raise Failed("ฐานข้อมูลปลายทางมีข้อมูลอยู่ กู้คืนได้เฉพาะชุดที่ยังว่าง")
        if stack.files("ls", "-A", "/data").strip():
            raise Failed("ที่เก็บไฟล์ปลายทางมีไฟล์อยู่ กู้คืนได้เฉพาะชุดที่ยังว่าง")
    else:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", database):
            raise Failed("ชื่อฐานข้อมูลใช้ได้เฉพาะ a-z 0-9 และ _")
        if stack.sql(f"select 1 from pg_database where datname = '{database}'", "postgres"):
            raise Failed(f"มีฐานข้อมูล {database} อยู่แล้ว ระบุชื่ออื่นด้วย --database")
        if storage.exists() and any(storage.iterdir()):
            raise Failed(f"{storage} มีไฟล์อยู่แล้ว ระบุที่อื่นด้วย --storage")
        stack.sql(f"create database {database}", "postgres")
    with (folder / "database.dump").open("rb") as file:
        stack.db("pg_restore", "--exit-on-error", "--no-owner", "-U", "judge", "-d", database,
                 stdin=file)
    if stack.prod:
        with tempfile.TemporaryFile() as archive:
            with tarfile.open(fileobj=archive, mode="w") as tar:
                for path in sorted((folder / "storage").iterdir()):
                    tar.add(path, path.name)
            archive.seek(0)
            stack.files("tar", "-C", "/data", "--no-same-owner", "-xf", "-", stdin=archive)
        listed = stack.files("sh", "-c", "cd /data && find . -type f -exec sha256sum {} +")
        found = {line[66:].removeprefix("./"): line[:64]
                 for line in listed.decode().splitlines()}
    else:
        shutil.copytree(folder / "storage", storage, dirs_exist_ok=True)
        found = contents(storage)
    # ทุกไฟล์ที่ฐานข้อมูลอ้างถึงต้องมีและเนื้อหาตรงกัน
    files_sql = " union all ".join(
        f"select storage_name || ' ' || sha256 from {table}"
        for table in stack.sql(TABLES_SQL, database).splitlines())
    rows = [line.split(" ") for line in stack.sql(files_sql, database).splitlines()]
    lost = [name for name, sha in rows if found.get(name) != sha]
    if lost:
        raise Failed(f"กู้แล้วแต่ไฟล์ที่ส่งหายหรือไม่ตรง {len(lost)} จาก {len(rows)} ไฟล์")
    print(f"กู้คืนแล้ว ไฟล์ที่ส่งครบ {len(rows)} ไฟล์ ฐานข้อมูล {database}")
    if not stack.prod:
        print(f"ถ้าจะใช้ชุดนี้ ให้แก้ DATABASE_URL และ STORAGE_DIR={storage} ใน .env แล้วเปิดระบบใหม่")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("save", "check", "restore"))
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--prod", action="store_true")
    parser.add_argument("--compose", help=argparse.SUPPRESS)  # ชุดทดสอบ
    parser.add_argument("--to", type=Path, default=ROOT.parent / "online-judge-backups")
    parser.add_argument("--storage", type=Path)
    parser.add_argument("--database", default="judge_restored")
    parser.add_argument("--keep", type=int, metavar="N",
                        help="เก็บเฉพาะ N ชุดล่าสุดที่คำสั่งนี้สร้าง ถ้าไม่ระบุจะไม่ลบอะไร")
    options = parser.parse_args(arguments)
    if options.action != "save" and not options.folder:
        parser.error("ระบุโฟลเดอร์สำรอง")
    if options.keep is not None and options.keep < 1:
        parser.error("--keep ต้องมากกว่า 0")
    stack = Stack(options.prod, options.compose)
    backend = ROOT / "backend"
    try:
        if options.action == "save":
            save(stack, options.to, options.storage or backend / "storage", options.keep)
        elif options.action == "check":
            check(options.folder)
            print("ไฟล์สำรองครบและตรงกับที่บันทึกไว้")
        else:
            restore(stack, options.folder, options.database,
                    (options.storage or backend / "storage-restored").resolve())
    except (Failed, OSError) as error:
        print(f"ไม่สำเร็จ: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
