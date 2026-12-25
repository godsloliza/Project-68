"""หาแถวทั้งหมดที่เป็นของบัญชีตัวอย่าง โดยไล่ตาม foreign key จึงไม่ต้องจดชื่อตาราง"""
import hashlib
from dataclasses import dataclass, field

from sqlalchemy import Connection, text

Key = str
Rows = dict[str, set[Key]]


@dataclass
class Link:
    child: str
    column: str
    parent: str
    target: str


@dataclass
class Schema:
    keys: dict[str, list[str]]
    links: list[Link]
    columns: dict[str, set[str]] = field(default_factory=dict)

    def key(self, table: str, alias: str = "t") -> str:
        """คีย์หลักเป็นข้อความเดียว คีย์ทั้งหมดของระบบเป็นตัวเลขหรือชื่อสั้น"""
        return "concat_ws(',', " + ", ".join(
            f'{alias}."{name}"' for name in self.keys[table]) + ")"


def schema(connection: Connection) -> Schema:
    keys: dict[str, list[str]] = {}
    for table, column in connection.execute(text(
            "SELECT c.relname, a.attname FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'public' "
            "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = ANY(i.indkey) "
            "WHERE i.indisprimary ORDER BY 1, a.attnum")):
        keys.setdefault(table, []).append(column)
    links = [Link(*row) for row in connection.execute(text(
        "SELECT c.relname, a.attname, p.relname, b.attname FROM pg_constraint f "
        "JOIN pg_class c ON c.oid = f.conrelid JOIN pg_class p ON p.oid = f.confrelid "
        "JOIN pg_attribute a ON a.attrelid = f.conrelid AND a.attnum = f.conkey[1] "
        "JOIN pg_attribute b ON b.attrelid = f.confrelid AND b.attnum = f.confkey[1] "
        "WHERE f.contype = 'f' AND f.connamespace = 'public'::regnamespace ORDER BY 1, 2"))]
    columns: dict[str, set[str]] = {}
    for table, column in connection.execute(text(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'public'")):
        columns.setdefault(table, set()).add(column)
    return Schema(keys, links, columns)


def owned(connection: Connection, about: Schema, users: list[int]) -> Rows:
    """บัญชี และทุกแถวที่อ้างถึงบัญชีหรือสิ่งที่เป็นของบัญชี ต่อกันไปจนหมด"""
    rows: Rows = {"users": {str(user) for user in users}}
    waiting = ["users"]
    while waiting:
        parent = waiting.pop()
        for link in about.links:
            if link.parent != parent:
                continue
            found = set(connection.scalars(text(
                f'SELECT {about.key(link.child)} FROM "{link.child}" t '
                f'JOIN "{parent}" p ON p."{link.target}" = t."{link.column}" '
                f'WHERE {about.key(parent, "p")} = ANY(:keys)'), {"keys": list(rows[parent])}))
            if found - rows.get(link.child, set()):
                rows[link.child] = rows.get(link.child, set()) | found
                waiting.append(link.child)
    return rows


def outside(connection: Connection, about: Schema, rows: Rows) -> dict[tuple[str, str], set[Key]]:
    """แถวตัวอย่างที่อ้างถึงสิ่งที่ไม่ใช่ตัวอย่าง แปลว่าบัญชีจริงใช้สิ่งนั้นอยู่"""
    found = {}
    for link in about.links:
        if link.parent == "roles" or not rows.get(link.child):
            continue
        keys = set(connection.scalars(text(
            f'SELECT {about.key(link.child)} FROM "{link.child}" t '
            f'JOIN "{link.parent}" p ON p."{link.target}" = t."{link.column}" '
            f'WHERE {about.key(link.child)} = ANY(:child) '
            f'AND NOT {about.key(link.parent, "p")} = ANY(:parent)'), {
                "child": list(rows[link.child]), "parent": list(rows.get(link.parent, ()))}))
        if keys:
            found[link.child, link.column] = keys
    return found


def files(connection: Connection, about: Schema, rows: Rows) -> dict[str, str | None]:
    """ชื่อไฟล์บนดิสก์ของแถวเหล่านี้ พร้อม sha256 ถ้ามีบันทึกไว้"""
    found = {}
    for table, keys in rows.items():
        if "storage_name" in about.columns[table]:
            sha = "sha256" if "sha256" in about.columns[table] else "NULL"
            found.update((name, digest) for name, digest in connection.execute(text(
                f'SELECT storage_name, {sha} FROM "{table}" t WHERE storage_name IS NOT NULL '
                f"AND {about.key(table)} = ANY(:keys)"), {"keys": list(keys)}))
    return found


def fingerprint(connection: Connection, about: Schema) -> dict[str, dict[Key, str]]:
    """ลายนิ้วมือของทุกแถวในทุกตาราง ใช้เทียบก่อนและหลัง"""
    return {table: dict(connection.execute(text(
        f'SELECT {about.key(table)}, md5(t::text) FROM "{table}" t')).all())
        for table in about.keys}


def file_prints(folder) -> dict[str, str]:
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir() if path.is_file()} if folder.is_dir() else {}


def changed(before: dict[str, dict[Key, str]], after: dict[str, dict[Key, str]]) -> list[str]:
    """แถวเดิมที่หายหรือไม่เหมือนเดิม แถวใหม่ไม่นับ"""
    return [f"{table} {key}" for table, rows in before.items() for key, value in rows.items()
            if after.get(table, {}).get(key) != value]
