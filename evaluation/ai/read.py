"""วัดลักษณะการเขียนทีละโปรแกรม รันใน container ที่ไม่มีเครือข่ายเท่านั้น วิธีรันอยู่ใน docs/ai-likelihood.md"""
import json
import signal
import sys
from importlib import import_module
from multiprocessing import get_context

from tree_sitter import Language, Parser

sys.path.insert(0, "/opt/oj")
from compare import GRAMMARS  # noqa: E402
from style import Program  # noqa: E402

PARSERS = {}


def one(line):
    row = json.loads(line)
    language = row["language"]
    if language not in PARSERS:
        grammar = import_module("tree_sitter_" + GRAMMARS[language])
        PARSERS[language] = Parser(Language(grammar.language()))
    source = row.pop("code").encode()
    signal.alarm(20)
    try:
        program = Program(set())
        program.add(1, source, PARSERS[language].parse(source).root_node)
        found = program.result()
        found.pop("traces")
        row.update(found)
    except Exception as error:
        row["error"] = type(error).__name__
    finally:
        signal.alarm(0)
    return json.dumps(row)


def stop(*_):
    raise TimeoutError


def init():
    signal.signal(signal.SIGALRM, stop)


if __name__ == "__main__":
    with get_context("fork").Pool(6, init) as pool:
        for out in pool.imap_unordered(one, sys.stdin, chunksize=50):
            print(out)
