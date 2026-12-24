"""นักศึกษา 100 คนส่งงานในช่วงท้ายก่อนหมดเวลา พร้อมกับเปิดหน้าอื่นอยู่

    python tests/load/run.py http://localhost:18080 <assignment_id>
"""
import os
import random
import sys
import threading
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime

import httpx

BASE, WORK = sys.argv[1], int(sys.argv[2])
# Windows ลอง IPv6 ของ localhost ก่อนราวสองวินาที เวลาที่วัดจะไม่ใช่ของระบบ
SERVER = BASE.replace("localhost", "127.0.0.1")
CODE = {
    "python": ("main.py", "a, b = map(int, input().split())\nprint(a + b)"),
    "c": ("main.c", '#include <stdio.h>\nint main(){int a,b;scanf("%d%d",&a,&b);'
                    'printf("%d",a+b);}'),
    "cpp": ("main.cpp", "#include <iostream>\nint main(){int a,b;std::cin>>a>>b;std::cout<<a+b;}"),
    "java": ("Main.java", "import java.util.*;class Main{public static void main(String[] x){"
             "var s=new Scanner(System.in);System.out.println(s.nextInt()+s.nextInt());}}"),
    "csharp": ("Program.cs", "var p=Console.ReadLine()!.Split();"
               "Console.WriteLine(int.Parse(p[0])+int.Parse(p[1]));"),
}
BROWSE = ["/dashboard", "/assignments", f"/assignments/{WORK}", "/notifications?limit=6",
          f"/submissions?assignment_id={WORK}&limit=50", "/reports/mine", "/judge"]
STAFF = [f"/reports/assignments/{WORK}", f"/reports/assignments/{WORK}/rows", "/dashboard",
         f"/assignments/{WORK}/roster", f"/assignments/{WORK}/judging", "/submissions"]
times: dict[str, list[float]] = defaultdict(list)
problems: Counter = Counter()
accepted: dict[int, int] = {}
lock = threading.Lock()


class Visitor:
    def __init__(self, name: str):
        self.http = httpx.Client(base_url=f"{SERVER}/api", timeout=30, headers={"Origin": BASE})
        seen = self.ask("login", "POST", "/auth/login", json={
            "email": f"{name}@example.com", "password": os.environ["LOAD_PASSWORD"]})
        # cookie เป็น Secure ไลบรารีจึงไม่ส่งผ่าน http เบราว์เซอร์ยอมให้เฉพาะ localhost
        self.http.headers["Cookie"] = seen.headers["set-cookie"].split(";")[0]

    def ask(self, label: str, method: str, path: str, **options) -> httpx.Response:
        begin = time.perf_counter()
        seen = self.http.request(method, path, **options)
        with lock:
            times[label].append(time.perf_counter() - begin)
            if seen.status_code >= 400:
                problems[f"{label} {seen.status_code}"] += 1
        return seen


def seconds_left() -> float:
    schedule = Visitor("teacher").http.get(f"/assignments/{WORK}/schedules").json()[0]
    return (datetime.fromisoformat(schedule["due_at"]) - datetime.now(UTC)).total_seconds()


def student(number: int) -> None:
    time.sleep(random.uniform(0, 8))
    me = Visitor(f"s{number:03}")
    hand_in = DUE - random.uniform(3, 12)
    while time.monotonic() < hand_in:
        path = random.choice(BROWSE)
        me.ask(path.split("?")[0], "GET", path)
        time.sleep(random.uniform(0.5, 2))
    language = list(CODE)[number % len(CODE)]
    name, code = CODE[language]
    sent = me.ask("submit", "POST", f"/assignments/{WORK}/submissions",
                  data={"language": language}, files=[("files", (name, code))])
    if sent.status_code != 201:
        with lock:
            problems[sent.json()["detail"]] += 1
        return
    made = sent.json()["id"]
    begin = time.monotonic()
    while time.monotonic() - begin < 180:
        seen = me.ask("result", "GET", f"/submissions/{made}").json()
        if seen["status"] not in ("queued", "running"):
            with lock:
                accepted[made] = round(time.monotonic() - begin)
                problems[f"verdict {seen['status']}"] += seen["status"] != "accepted"
            return
        time.sleep(random.uniform(1.5, 2.5))


def staff(stop: threading.Event) -> None:
    me = Visitor("teacher")
    while not stop.wait(1):
        path = random.choice(STAFF)
        me.ask(f"staff {path}", "GET", path)


DUE = time.monotonic() + seconds_left()
stop = threading.Event()
teachers = [threading.Thread(target=staff, args=(stop,)) for _ in range(2)]
students = [threading.Thread(target=student, args=(number,)) for number in range(100)]
for thread in teachers + students:
    thread.start()
for thread in students:
    thread.join()
stop.set()
for thread in teachers:
    thread.join()

print(f"{'':34}{'ครั้ง':>6}{'p50':>8}{'p95':>8}{'max':>8}  ms")
for label, values in sorted(times.items(), key=lambda item: -max(item[1])):
    values.sort()
    points = values[len(values) // 2], values[int(len(values) * 0.95)], values[-1]
    print(f"{label:34}{len(values):6}" + "".join(f"{value * 1000:8.0f}" for value in points))
print("ส่งสำเร็จและได้ผล", len(accepted), "จาก 100, นานสุด", max(accepted.values(), default=0), "วินาที")
print("ปัญหา", dict(+problems) or "ไม่มี")
sys.exit(len(accepted) != 100 or bool(+problems))
