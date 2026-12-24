# ระบบตรวจโค้ดอัตโนมัติ

เว็บแอปสำหรับรายวิชาเขียนโปรแกรม อาจารย์สร้างโจทย์ นักศึกษาส่งโค้ด แล้วระบบตรวจคำตอบและวิเคราะห์ความคล้ายของซอร์สโค้ด

**สถานะ:** Phase 3 เสร็จแล้ว ใช้งานได้คือการเข้าสู่ระบบ การจัดการผู้ใช้ นำเข้านักศึกษาจาก CSV รายวิชาและกลุ่มเรียน หน้าภาพรวม และบันทึกการใช้งาน ส่วนการส่งงาน ตรวจโค้ด และวิเคราะห์ความคล้ายยังไม่มี

## สิ่งที่ต้องติดตั้ง

- Docker Desktop
- Python 3.15
- Node.js 24 ขึ้นไป

## ติดตั้งครั้งแรก (Windows PowerShell)

เปิด Docker Desktop แล้วรันจากโฟลเดอร์หลักของโปรเจกต์

```powershell
docker compose up -d
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python setup_env.py
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python create_admin.py
cd ..\frontend
npm install
```

`setup_env.py` สร้าง `backend/.env` พร้อม `SECRET_KEY` แบบสุ่ม ไฟล์นี้ไม่อยู่ใน git และห้ามส่งให้ผู้อื่น

> ถ้าฐานข้อมูลมีตารางจากเวอร์ชันก่อนใช้ Alembic ให้สำรองข้อมูล แล้วรัน `.\.venv\Scripts\python -m alembic stamp 0001` หนึ่งครั้งก่อน `upgrade head`

## เปิดใช้งาน

เปิด Docker Desktop แล้วรันจากโฟลเดอร์หลักของโปรเจกต์

```powershell
.\start.cmd
```

คำสั่งนี้เปิดฐานข้อมูล backend และหน้าเว็บ แล้วเปิดเบราว์เซอร์เมื่อพร้อม backend และหน้าเว็บอยู่คนละหน้าต่าง กด Ctrl+C ในแต่ละหน้าต่างเพื่อปิด ส่วนที่เปิดอยู่แล้วจะใช้ต่อ

### เปิดทีละส่วน

ต้องเปิดทั้งสองหน้าต่าง ถ้าเปิดแค่หน้าเว็บจะขึ้นว่าเซิร์ฟเวอร์ API ยังไม่ทำงาน

หน้าต่างที่ 1:

```powershell
docker compose up -d
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

หน้าต่างที่ 2:

```powershell
cd frontend
npm run dev
```

เปิด <http://localhost:5173>

### ลืมรหัสผ่านผู้ดูแลระบบ

ดับเบิลคลิก `reset-password.cmd` แล้วทำตามข้อความ ต้องเปิดฐานข้อมูลอยู่ (`start.cmd`) รหัสผ่านที่พิมพ์จะไม่แสดงบนหน้าจอ เมื่อเสร็จแล้ว session เดิมของบัญชีนั้นใช้ไม่ได้ทั้งหมด

### เพิ่มผู้ใช้

ผู้ดูแลระบบใช้เมนู **ผู้ใช้**

- **เพิ่มผู้ใช้** สร้างทีละคน ระบบแสดงรหัสผ่านชั่วคราวครั้งเดียว ผู้ใช้ต้องตั้งรหัสเองเมื่อเข้าสู่ระบบครั้งแรก
- **นำเข้าจาก CSV** สร้างนักศึกษาได้ครั้งละไม่เกิน 300 คน (ไฟล์ไม่เกิน 256 KB) ใช้คอลัมน์ `email`, `full_name` และ `student_code` ใน Excel ให้บันทึกเป็น CSV UTF-8 ระบบตรวจทุกแถวก่อน ถ้ามีแถวผิดจะไม่บันทึกเลย เมื่อสำเร็จจะได้ไฟล์รหัสผ่านชั่วคราวซึ่งดาวน์โหลดซ้ำภายหลังไม่ได้
- ระบบไม่มีการลบบัญชี ให้ใช้ **ปิดใช้งาน** เพื่อเก็บประวัติไว้

### รายวิชาและกลุ่มเรียน

หนึ่งวิชามีได้หลายกลุ่มเรียน แต่ละกลุ่มมีผู้สอน ภาคเรียน และรหัสเข้าร่วมของตัวเอง

| สิทธิ์ | ทำได้ |
|---|---|
| ผู้ดูแลระบบ | จัดการทุกวิชาและทุกกลุ่ม กำหนดผู้สอน |
| ผู้รับผิดชอบวิชา | แก้ไขหรือปิดวิชา และเพิ่มกลุ่มที่ตนสอน |
| ผู้สอนของกลุ่ม | จัดการนักศึกษาและรหัสเข้าร่วมเฉพาะกลุ่มของตน |
| นักศึกษา | เข้าร่วมด้วยรหัส และเห็นเฉพาะวิชาของตน อยู่ได้วิชาละหนึ่งกลุ่ม |

วิชาหรือกลุ่มที่ปิดแล้วรับนักศึกษาเพิ่มไม่ได้ แต่ข้อมูลเดิมยังอยู่

## อัปเดตจากเวอร์ชันก่อน

สำรองฐานข้อมูลก่อน แล้วรันจากโฟลเดอร์หลักของโปรเจกต์

```powershell
cd backend
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m alembic upgrade head
cd ..\frontend
npm install
```

## ทดสอบ

ชุดทดสอบใช้ PostgreSQL และ Redis ชั่วคราวที่พอร์ต 55432 และ 56379 ไม่แตะฐานข้อมูลที่ใช้งานอยู่ และหยุดทันทีถ้าพบว่าใช้ฐานข้อมูลอื่นหรือ `SECRET_KEY` จาก `.env` ส่วน `npm run e2e` ทดสอบหน้าเว็บด้วย Microsoft Edge ที่มากับ Windows

```powershell
docker compose -f docker-compose.test.yml up -d --wait
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
cd ..\frontend
npm run lint
npm run build
npm run e2e -- --trace off
cd ..
docker compose -f docker-compose.test.yml down
```

## โครงสร้างโฟลเดอร์

| ที่อยู่ | หน้าที่ |
|---|---|
| `backend/app/api/` | รับคำขอ ตรวจสิทธิ์ และตอบกลับ |
| `backend/app/services/` | กฎการทำงานของระบบ |
| `backend/app/models/` | ตารางในฐานข้อมูล |
| `backend/app/schemas/` | รูปแบบและเงื่อนไขของข้อมูลเข้าออก |
| `backend/app/core/` | ค่าตั้งต้น ฐานข้อมูล Redis รหัสผ่าน และ session |
| `backend/migrations/` | การเปลี่ยนโครงสร้างฐานข้อมูล (Alembic) |
| `backend/tests/` | ชุดทดสอบ |
| `frontend/e2e/` | ชุดทดสอบในเบราว์เซอร์ (Playwright) |
| `frontend/src/pages/` | หน้าเว็บแต่ละหน้า |
| `frontend/src/components/` | โครงหน้า ตัวกันสิทธิ์ และสถานะโหลด ว่าง ผิดพลาด |
| `sandbox/` | ต้นแบบการรันโค้ดใน Docker และ JPlag จาก Phase 1 |
| `scripts/` | ส่วนเสริมของ `start.cmd` และ `reset-password.cmd` |
| `docs/` | เอกสารและผลการทดลอง |

## ความปลอดภัย

- session อยู่ใน cookie แบบ HttpOnly และ SameSite=Strict คำขอที่เปลี่ยนข้อมูลต้องมาจากที่อยู่ใน `ALLOWED_ORIGINS`
- เปลี่ยนรหัสผ่าน เปลี่ยนสิทธิ์ หรือปิดบัญชีแล้ว session เดิมใช้ไม่ได้ทันที
- รหัสผ่านชั่วคราวใช้เข้าได้แต่ต้องตั้งรหัสใหม่ก่อนใช้ส่วนอื่น ระบบเก็บเฉพาะ hash
- CSV ที่ระบบสร้างป้องกันไม่ให้ Excel รันข้อความเป็นสูตร
- login ผิด 5 ครั้งต้องรอไม่เกิน 15 นาที
- เมื่อเปิดใช้จริงผ่าน HTTPS ให้ตั้ง `COOKIE_SECURE=true`, แก้ `ALLOWED_ORIGINS` และเปลี่ยนรหัสผ่านฐานข้อมูลใน `docker-compose.yml`
- ถ้าวาง reverse proxy ไว้หน้า backend ต้องตั้ง `--proxy-headers` และ `--forwarded-allow-ips` ของ uvicorn เพื่อให้การจำกัด login และบันทึกการใช้งานเห็น IP จริง
