"""python -m demo start | reset   เรียกผ่าน start-demo.cmd และ reset-demo.cmd"""
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

from demo import place

COMPOSE = ["docker", "compose", "--progress", "quiet", "-f",
           str(place.ROOT / "docker-compose.demo.yml"), "-p", "online-judge-demo"]


class Stop(Exception):
    """ข้อความแสดงให้ผู้ใช้"""


def busy(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def services() -> None:
    if not shutil.which("docker"):
        raise Stop("ไม่พบ Docker กรุณาติดตั้ง Docker Desktop")
    if subprocess.run(["docker", "info"], capture_output=True).returncode:
        raise Stop("Docker ยังไม่ทำงาน กรุณาเปิด Docker Desktop รอจนพร้อม แล้วลองใหม่")
    if subprocess.run([*COMPOSE, "up", "-d", "--wait"]).returncode:
        raise Stop("เปิดฐานข้อมูลของระบบสาธิตไม่ได้ ดูข้อความด้านบน")


def free_ports() -> None:
    for port in (place.API_PORT, place.WEB_PORT):
        if busy(port):
            raise Stop(f"พอร์ต {port} ถูกใช้อยู่ ถ้าระบบสาธิตเปิดค้างไว้ ให้ปิดหน้าต่างนั้นก่อน")


def start(browser: bool) -> None:
    free_ports()
    vite = place.ROOT / "frontend" / "node_modules" / "vite" / "bin" / "vite.js"
    if not vite.exists():
        raise Stop("ยังไม่ได้ติดตั้งหน้าเว็บ ทำขั้นตอนติดตั้งครั้งแรกใน README.md ก่อน")
    print("1/3 ฐานข้อมูลของระบบสาธิต")
    services()
    if subprocess.run([sys.executable, "-m", "worker.images"], cwd=place.BACKEND).returncode:
        raise Stop("สร้าง image ของตัวตรวจไม่สำเร็จ ดูข้อความด้านบน")
    place.enter()
    from demo import data

    if data.ready():
        data.upgrade()
        if days := data.move_dates():
            print(f"    เลื่อนวันที่ของข้อมูลตัวอย่างไปข้างหน้า {days} วัน")
    else:
        from demo import seed

        print("    ครั้งแรกจะส่งงานตัวอย่างให้ตัวตรวจจริงตรวจ ใช้เวลาประมาณ 5 ถึง 10 นาที")
        seed.run()
    print("2/3 เปิดระบบ")
    children = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port",
                          str(place.API_PORT), "--log-level", "warning"], cwd=place.BACKEND),
        subprocess.Popen([sys.executable, "-m", "worker"], cwd=place.BACKEND),
        subprocess.Popen(
            ["node", str(vite), "--host", "127.0.0.1", "--port", str(place.WEB_PORT),
             "--strictPort", "--logLevel", "warn"],
            cwd=place.ROOT / "frontend", env=_web_environment()),
    ]
    try:
        _wait(children)
        print(f"3/3 พร้อมใช้งานที่ {place.WEB}")
        print(f"    บัญชีและรหัสผ่านอยู่ในไฟล์ {place.ACCOUNTS}")
        print("    ปิดระบบสาธิตด้วย Ctrl+C ในหน้าต่างนี้")
        if browser:
            webbrowser.open(place.WEB)
        while all(child.poll() is None for child in children):
            time.sleep(1)
        raise Stop("ส่วนหนึ่งของระบบหยุดเอง ดูข้อความด้านบน")
    except KeyboardInterrupt:
        print("กำลังปิดระบบสาธิต")
    finally:
        # Ctrl+C ไปถึงทุกโปรแกรมในหน้าต่างอยู่แล้ว ที่นี่เก็บตัวที่ยังไม่จบ
        for child in children:
            try:
                child.wait(15)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                child.terminate()


def _web_environment() -> dict[str, str]:
    import os

    return os.environ | {"API_URL": f"http://127.0.0.1:{place.API_PORT}"}


def _wait(children: list[subprocess.Popen]) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if any(child.poll() is not None for child in children):
            raise Stop("เปิดระบบไม่สำเร็จ ดูข้อความด้านบน")
        try:
            # ถาม API ก่อน เพราะหน้าเว็บพิมพ์ข้อผิดพลาดยาวเมื่อ API ยังไม่พร้อม
            for address in (f"http://127.0.0.1:{place.API_PORT}", place.WEB):
                urllib.request.urlopen(f"{address}/api/health", timeout=3).close()
            return
        except OSError:
            time.sleep(0.5)
    raise Stop("ระบบสาธิตไม่พร้อมภายใน 60 วินาที")


def reset(confirmed: bool) -> None:
    free_ports()
    print("คืนระบบสาธิตเป็นค่าเริ่มต้น สิ่งที่เพิ่มหรือแก้ในระบบสาธิตจะหายไป ระบบจริงไม่เกี่ยวข้อง")
    if not confirmed and input("พิมพ์ y แล้วกด Enter เพื่อยืนยัน: ").strip().lower() != "y":
        print("ยกเลิกแล้ว ไม่มีอะไรเปลี่ยน")
        return
    services()
    place.enter()
    from demo import data

    if not data.ready():
        raise Stop("ยังไม่มีข้อมูลสาธิต เปิด start-demo.cmd ก่อน")
    if data.reset():
        print("คืนค่าเริ่มต้นแล้ว เปิดด้วย start-demo.cmd")
    else:
        print("ข้อมูลตัวอย่างเป็นของรุ่นเก่า start-demo.cmd ครั้งถัดไปจะสร้างชุดใหม่ ใช้เวลา 5 ถึง 10 นาที")


def main() -> int:
    command, *options = sys.argv[1:] or ["start"]
    try:
        if command == "start":
            start("--no-browser" not in options)
        elif command == "reset":
            reset("--yes" in options)
        else:
            raise Stop("ใช้ได้เฉพาะ start และ reset")
    except (Stop, place.NotDemo) as error:
        print(f"ผิดพลาด: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
