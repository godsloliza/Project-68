"""เลือกโปรแกรมจากสองชุดข้อมูลแล้วเขียนเป็น JSONL อ่านเป็นข้อมูลเท่านั้น ไม่รันโค้ด

    python pick.py rosetta.parquet codet.parquet picked.jsonl
"""
import hashlib
import json
import random
import sys

import pyarrow.parquet as pq

NAMES = {"Python": "python", "C": "c", "cpp": "cpp", "Java": "java", "C#": "csharp"}
HUMANS, PER_MODEL = 2000, 400  # ต่อภาษาต่อแหล่ง ของ CoDET-M4


def main(rosetta, codet, target):
    seen = set()
    with open(target, "w", encoding="utf-8") as out:
        def put(code, **about):
            same = (about["language"], hashlib.sha256(" ".join(code.split()).encode()).digest())
            if same in seen or not code.strip() or len(code) > 100_000:
                return False
            out.write(json.dumps({"id": len(seen), "code": code, **about}) + "\n")
            seen.add(same)
            return True

        columns = ["task_name", "language_name", "code", "target"]
        for row in pq.read_table(rosetta, columns=columns).to_pylist():
            if row["language_name"] in NAMES and row["code"]:
                ai = row["target"] != "Human_written"
                put(row["code"], language=NAMES[row["language_name"]], data="rosetta",
                    task=row["task_name"], ai=ai, model="starcoder2" if ai else "human",
                    source="rosetta")

        table = pq.read_table(codet, columns=["code", "language", "model", "target", "source"])
        groups = {}
        about = [table[name].to_pylist() for name in ("language", "model", "target", "source")]
        for at, (language, model, kind, source) in enumerate(zip(*about, strict=True)):
            who = "human" if kind == "human" else model
            groups.setdefault((language, source, who), []).append(at)
        order = random.Random(20261225)
        for (language, source, who), rows in sorted(groups.items()):
            order.shuffle(rows)
            want = HUMANS if who == "human" else PER_MODEL
            for at in rows:
                if not want:
                    break
                code = table["code"][at].as_py()
                if code and put(code, language=language, data="codet", task="",
                                ai=who != "human", model=who, source=source):
                    want -= 1
    print(len(seen))


main(*sys.argv[1:])
