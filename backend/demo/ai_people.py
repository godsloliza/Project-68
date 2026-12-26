"""ตัวอย่างคนที่ใช้ AI: วิชาแยกหนึ่งวิชา ส่งผ่าน API จริง ผลที่เห็นมาจากตัวตรวจจริงทั้งหมด

โค้ดในไฟล์นี้แต่งขึ้นเพื่อสาธิต ไม่ได้ใช้ปรับตัวตรวจ ถ้าตัวตรวจไม่พบก็แสดงตามนั้น
"""
import io
import zipfile
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models import AiCheck, Submission
from demo import seed

STUDENTS = ["ปลายฝน", "ขอบฟ้า", "ไอหมอก", "ต้นไผ่", "ดอกหญ้า", "แก้วใส", "ลมหนาว", "พลอยดาว",
            "ทรายทอง", "สายธาร"]
COURSE = ("CS103", "ตัวอย่างการตรวจการใช้ AI")
OPEN_DAYS = 60

READ = "\n\nข้อมูลเข้า\nบรรทัดแรกคือจำนวน n บรรทัดที่สองคือจำนวนเต็ม n จำนวน\n\nผลลัพธ์\n"
# ชื่อ คำอธิบาย ข้อกำหนดเรื่อง AI และชุดทดสอบ
WORKS = {
    "total": ("ผลรวมและค่าเฉลี่ย", "หาผลรวม และค่าเฉลี่ยปัดเศษทิ้ง ของจำนวนที่ไม่ติดลบ"
              + READ + "ผลรวมและค่าเฉลี่ย คั่นด้วยช่องว่าง", None,
              (("3\n1 2 6", "9 3"), ("4\n5 5 5 6", "21 5"))),
    "even": ("นับเลขคู่และเลขคี่", "นับว่ามีเลขคู่และเลขคี่อย่างละกี่จำนวน"
             + READ + "จำนวนเลขคู่และเลขคี่ คั่นด้วยช่องว่าง", None,
             (("5\n1 2 3 4 5", "2 3"), ("2\n8 0", "2 0"))),
    "largest": ("ค่ามากที่สุดและตำแหน่ง", "หาค่ามากที่สุดและตำแหน่งแรกที่พบ เริ่มนับจาก 1"
                + READ + "ค่ามากที่สุดและตำแหน่ง คั่นด้วยช่องว่าง", None,
                (("4\n3 9 2 9", "9 2"), ("1\n7", "7 1"))),
    "scores": ("สรุปคะแนนสอบ (ห้ามใช้ AI)", "หาคะแนนสูงสุด ต่ำสุด และจำนวนคนที่ได้ 50 ขึ้นไป"
               + READ + "สามค่าคั่นด้วยช่องว่าง", "forbidden",
               (("5\n40 75 50 90 12", "90 12 3"), ("1\n49", "49 49 0"))),
    "clock": ("แปลงวินาทีเป็นเวลา (ใช้ AI ได้ แต่ต้องแจ้ง)",
              "แปลงจำนวนวินาทีเป็นชั่วโมง นาที และวินาที\n\nข้อมูลเข้า\nจำนวนเต็มไม่ติดลบหนึ่งจำนวน"
              "\n\nผลลัพธ์\nสามค่าคั่นด้วยช่องว่าง", "declare",
              (("3661", "1 1 1"), ("59", "0 0 59"), ("7200", "2 0 0"))),
}

# งานเดิมของสามคนที่มีงานก่อนหน้าพอให้เทียบ เขียนติดกันและย่อหน้า 2 ช่องหรือแท็บ
OLD_PYTHON = {
    "total": """n=int(input())
a=list(map(int,input().split()))
def add(a,n):
  s=0
  for i in range(0,n):
    s=s+a[i]
  return s
s=add(a,n)
print(s,s//n)
""",
    "even": """n=int(input())
a=list(map(int,input().split()))
def count(a,n):
  c=0
  for i in range(0,n):
    if a[i]%2==0:
      c=c+1
  return c
c=count(a,n)
print(c,n-c)
""",
    "largest": """n=int(input())
a=list(map(int,input().split()))
def find(a,n):
  p=0
  for i in range(1,n):
    if a[i]>a[p]:
      p=i
  return p
p=find(a,n)
print(a[p],p+1)
"""}
OLD_PYTHON_2 = {
    "total": """n=int(input())
x=input().split()
t=0
k=0
while k<n:
\tt=t+int(x[k])
\tk=k+1
m=t//n
print(t,m)
""",
    "even": """n=int(input())
x=input().split()
e=0
o=0
k=0
while k<n:
\tif int(x[k])%2==0:
\t\te=e+1
\telse:
\t\to=o+1
\tk=k+1
print(e,o)
""",
    "largest": """n=int(input())
x=input().split()
b=int(x[0])
p=1
k=1
while k<n:
\tif int(x[k])>b:
\t\tb=int(x[k])
\t\tp=k+1
\tk=k+1
print(b,p)
"""}
OLD_C = {
    "total": """#include <stdio.h>
int main()
{
\tint n,i,x,s=0;
\tscanf("%d",&n);
\tfor(i=0;i<n;i++)
\t{
\t\tscanf("%d",&x);
\t\ts=s+x;
\t}
\tprintf("%d %d\\n",s,s/n);
\treturn 0;
}
""",
    "even": """#include <stdio.h>
int main()
{
\tint n,i,x,c=0;
\tscanf("%d",&n);
\tfor(i=0;i<n;i++)
\t{
\t\tscanf("%d",&x);
\t\tif(x%2==0)
\t\t{
\t\t\tc=c+1;
\t\t}
\t}
\tprintf("%d %d\\n",c,n-c);
\treturn 0;
}
""",
    "largest": """#include <stdio.h>
int main()
{
\tint n,i,x,b=0,p=0;
\tscanf("%d",&n);
\tfor(i=0;i<n;i++)
\t{
\t\tscanf("%d",&x);
\t\tif(i==0||x>b)
\t\t{
\t\t\tb=x;
\t\t\tp=i+1;
\t\t}
\t}
\tprintf("%d %d\\n",b,p);
\treturn 0;
}
"""}

NEW_PYTHON = '''def summarize_scores(score_list):
    """Return the highest score, the lowest score and the number of passes."""
    highest_score = max(score_list)
    lowest_score = min(score_list)
    passed_count = sum(1 for current_score in score_list if current_score >= 50)
    return highest_score, lowest_score, passed_count


def main():
    student_count = int(input())
    score_list = [int(part) for part in input().split()][:student_count]
    highest_score, lowest_score, passed_count = summarize_scores(score_list)
    print(highest_score, lowest_score, passed_count)


if __name__ == "__main__":
    main()
'''
# นักศึกษา งาน ภาษา โค้ด   ลำดับสำคัญ งานเดิมต้องส่งก่อน
SENT = [
    *((student, work, language, code) for student, language, old in (
        (5, "python", OLD_PYTHON), (6, "c", OLD_C), (7, "python", OLD_PYTHON_2))
      for work, code in old.items()),
    # ข้อความจากการคุยกับ AI ติดมา
    (0, "scores", "python", """# แน่นอนครับ นี่คือโค้ด Python สำหรับสรุปคะแนนสอบ
n = int(input())
scores = list(map(int, input().split()))

# หาคะแนนสูงสุดและต่ำสุด
highest = max(scores)
lowest = min(scores)

# นับจำนวนคนที่สอบผ่าน
passed = 0
for score in scores:
    if score >= 50:
        passed += 1

print(highest, lowest, passed)
# หวังว่าโค้ดนี้จะช่วยคุณได้นะครับ
"""),
    (1, "scores", "java", """// Here is the complete Java solution for your problem:
import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        int count = scanner.nextInt();
        int highest = Integer.MIN_VALUE;
        int lowest = Integer.MAX_VALUE;
        int passed = 0;
        for (int i = 0; i < count; i++) {
            int score = scanner.nextInt();
            highest = Math.max(highest, score);
            lowest = Math.min(lowest, score);
            if (score >= 50) {
                passed++;
            }
        }
        System.out.println(highest + " " + lowest + " " + passed);
    }
}
// Let me know if you want me to explain any part of the code!
"""),
    (2, "scores", "c", """/* Generated by ChatGPT */
#include <stdio.h>

int main(void) {
    int count, score;
    int highest = 0, lowest = 100, passed = 0;
    scanf("%d", &count);
    for (int i = 0; i < count; i++) {
        scanf("%d", &score);
        if (score > highest) highest = score;
        if (score < lowest) lowest = score;
        if (score >= 50) passed++;
    }
    printf("%d %d %d\\n", highest, lowest, passed);
    return 0;
}
"""),
    # คัดลอกมาทั้งก้อนจนคอมไพล์ไม่ผ่าน
    (3, "clock", "cpp", """```cpp
#include <iostream>
using namespace std;

int main() {
    int total;
    cin >> total;
    int hours = total / 3600;
    int minutes = (total % 3600) / 60;
    int seconds = total % 60;
    cout << hours << " " << minutes << " " << seconds << endl;
    return 0;
}
```
"""),
    # แจ้งไว้ตามข้อกำหนดของงาน
    (4, "clock", "csharp", """// แจ้งอาจารย์: ใช้ Gemini ช่วยเขียนส่วนคำนวณนาที ส่วนที่เหลือเขียนเอง
using System;

class Program
{
    static void Main()
    {
        int total = int.Parse(Console.ReadLine());
        int hours = total / 3600;
        int minutes = total % 3600 / 60;
        int seconds = total % 60;
        Console.WriteLine($"{hours} {minutes} {seconds}");
    }
}
"""),
    # สไตล์เปลี่ยนชัดเจนจากงานก่อนหน้า
    (5, "scores", "python", NEW_PYTHON),
    (6, "clock", "c", """#include <stdio.h>

static void print_clock(int total_seconds) {
    int hour_count = total_seconds / 3600;
    int minute_count = (total_seconds % 3600) / 60;
    int second_count = total_seconds % 60;
    printf("%d %d %d\\n", hour_count, minute_count, second_count);
}

int main(void) {
    int total_seconds = 0;
    if (scanf("%d", &total_seconds) != 1) {
        return 1;
    }
    print_clock(total_seconds);
    return 0;
}
"""),
    # ทั้งสองอย่าง
    (7, "scores", "python", "# Sure! Here's a clean Python solution:\n" + NEW_PYTHON.replace(
        "summarize_scores", "analyze_scores").replace("score_list", "all_scores")),
    # ลบข้อความออกแล้ว ตัวตรวจไม่มีอะไรให้พบ และไม่มีงานเก่าให้เทียบ
    (8, "scores", "python", NEW_PYTHON.replace("student_count", "number_of_students")),
    (9, "clock", "java", """import java.util.Scanner;

public class Main {
    private static final int SECONDS_PER_HOUR = 3600;
    private static final int SECONDS_PER_MINUTE = 60;

    public static void main(String[] args) {
        try (Scanner scanner = new Scanner(System.in)) {
            int totalSeconds = scanner.nextInt();
            int hours = totalSeconds / SECONDS_PER_HOUR;
            int minutes = (totalSeconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE;
            int seconds = totalSeconds % SECONDS_PER_MINUTE;
            System.out.printf("%d %d %d%n", hours, minutes, seconds);
        }
    }
}
"""),
]
ZIPPED = 2  # คนนี้ส่งเป็น ZIP
SHOWN = "forbidden", "declare"


def _files(student: int, language: str, code: str) -> list:
    name = seed.programs.FILE_NAMES[language]
    if student != ZIPPED:
        return [("files", (name, code.encode()))]
    package = io.BytesIO()
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr(f"homework/{name}", code)
        archive.writestr("homework/README.txt", "งานสรุปคะแนนสอบ\n")
    return [("files", ("homework.zip", package.getvalue()))]


def send(teacher: TestClient, students: list[TestClient], code: str, name: str, forget) -> dict:
    """สร้างวิชาและส่งงาน คืนเลขที่งานตามชื่อใน WORKS และเลขที่การส่งตามนักศึกษาและงาน"""
    ok, now = seed.ok, datetime.now(UTC)
    course = ok(teacher.post("/api/courses", json={"code": code, "name": name}))["id"]
    section = ok(teacher.post(f"/api/courses/{course}/sections", json={
        "name": "1", "term": "1/2569"}))
    forget()
    for student in students:
        ok(student.post("/api/sections/join", json={"join_code": section["join_code"]}))
    works = {}
    for key, (title, description, policy, cases) in WORKS.items():
        work = works[key] = ok(teacher.post(f"/api/courses/{course}/assignments", json={
            "title": title, "description": description, "ai_policy": policy,
            "allowed_languages": list(seed.programs.EXTENSIONS)}))["id"]
        for number, (given, answer) in enumerate(cases):
            ok(teacher.post(f"/api/assignments/{work}/test-cases", json={
                "input_data": given, "expected_output": answer, "is_hidden": number > 0}))
        ok(teacher.put(f"/api/assignments/{work}/schedules/{section['id']}", json={
            "opens_at": (now - timedelta(minutes=1)).isoformat(),
            "due_at": (now + timedelta(days=OPEN_DAYS)).isoformat(), "late_until": None}))
        ok(teacher.patch(f"/api/assignments/{work}/status", json={"status": "published"}))
    sent = {}
    for student, work, language, code_ in SENT:
        forget()
        sent[student, work] = ok(students[student].post(
            f"/api/assignments/{works[work]}/submissions", data={"language": language},
            files=_files(student, language, code_)))["id"]
    return {"works": list(works.values()), "sent": sent}


def finish(teacher: TestClient, made: dict) -> None:
    """รอตัวตรวจจริงตรวจและเช็กการใช้ AI แล้วให้อาจารย์ตัวอย่างบันทึกผลสองราย ที่เหลือปล่อยไว้ให้ลอง"""
    works, sent = made["works"], made["sent"]
    seed.judge(works)

    def done() -> bool:
        with SessionLocal() as db:
            return db.scalar(select(func.count(AiCheck.id)).join(Submission).where(
                Submission.assignment_id.in_(works), AiCheck.status == "done")) == len(SENT)

    seed._until(done, 600, "การตรวจการใช้ AI")
    for key, result, note in (
            ((1, "scores"), "talk", "นัดคุยในคาบหน้า ให้อธิบายการหาค่าสูงสุดและต่ำสุด"),
            ((4, "clock"), "cleared", "แจ้งไว้ในคอมเมนต์แล้วว่าใช้ช่วยส่วนใด")):
        seed.ok(teacher.put(f"/api/submissions/{sent[key]}/ai-check/review",
                            json={"review": result, "note": note}))


def report(made: dict) -> list[str]:
    """สิ่งที่ตัวตรวจพบจริงของแต่ละการส่งในสองงานหลัก"""
    with SessionLocal() as db:
        found = dict(db.execute(select(AiCheck.submission_id, AiCheck.traces).where(
            AiCheck.submission_id.in_(made["sent"].values()))).all())
    return [f"{STUDENTS[student]} {WORKS[work][0]}: ข้อความ {len(found[key])} แห่ง"
            for (student, work), key in made["sent"].items() if WORKS[work][2] in SHOWN]
