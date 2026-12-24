# ติดตั้งใช้งานจริง

ชุดใช้งานจริงอยู่ใน `deploy/` แยกจากชุดพัฒนาทั้งหมด (`start.cmd` และ `docker-compose.yml`) มีหน้าเว็บที่ build แล้ว API ตัวตรวจ PostgreSQL และ Redis มีเพียงหน้าเว็บที่เปิดพอร์ต และเปิดเฉพาะ `127.0.0.1`

## อ่านก่อน: ตัวตรวจต้องอยู่บนเครื่องที่ยอมเสียได้

ตัวตรวจ (worker) เรียก Docker ผ่าน `/var/run/docker.sock` **ใครควบคุมตัวตรวจได้ก็เท่ากับเป็นผู้ดูแลเครื่องนั้น** และโค้ดของนักศึกษารันบนเคอร์เนลเดียวกับ Docker ของเครื่อง

- ให้ทั้งชุดอยู่บนเครื่องหรือ VM ที่ใช้กับระบบนี้อย่างเดียว อย่าวางรวมกับระบบอื่นของมหาวิทยาลัย
- ถ้าทำได้ ให้แยกตัวตรวจไปอีก VM หนึ่ง ชุดนี้ยังไม่ได้เตรียมไฟล์ให้ เพราะต้องมีที่เก็บไฟล์ร่วม (`/data`) และเปิด PostgreSQL กับ Redis ให้ VM นั้นผ่านเครือข่ายส่วนตัวที่เข้ารหัส
- อัปเดตเคอร์เนลและ Docker ของเครื่องสม่ำเสมอ

## สิ่งที่ต้องมี

- Linux 64 บิต (x86-64) ที่มี Docker Engine และ Compose v2 ชุดนี้ทดสอบบน Docker Desktop สำหรับ Windows เท่านั้น **ยังไม่ได้ทดสอบบนเครื่อง Linux จริง**
- หน่วยความจำ 8 GB ขึ้นไปสำหรับตรวจพร้อมกัน 4 งาน และพื้นที่ว่าง 20 GB
- Python 3.12 ขึ้นไปบนเครื่อง ใช้สร้างค่าลับและสำรองข้อมูล
- ชื่อโดเมนและตัวที่ทำ HTTPS อยู่หน้าเว็บ (Caddy, nginx หรือของหน่วยงาน) ระบบใช้ cookie ที่ส่งผ่าน HTTPS เท่านั้น

## ติดตั้ง

รันจากโฟลเดอร์หลักของโปรเจกต์ เปลี่ยนที่อยู่เว็บเป็นของจริง

```bash
python3 deploy/setup_env.py https://judge.example.ac.th
stat -c %g /var/run/docker.sock
```

ใส่ตัวเลขจากคำสั่งที่สองที่ `DOCKER_GID` ใน `deploy/.env` แล้วทำต่อ

```bash
docker compose -f deploy/compose.yml --env-file deploy/.env build
docker compose -f deploy/compose.yml --env-file deploy/.env run --rm worker python -m worker.images
docker compose -f deploy/compose.yml --env-file deploy/.env up -d --wait
docker compose -f deploy/compose.yml --env-file deploy/.env exec api python create_admin.py
```

คำสั่งที่สองสร้าง sandbox ของทุกภาษา ใช้เวลาหลายนาทีและดาวน์โหลดหลาย GB คำสั่งสุดท้ายถามอีเมลและรหัสผ่านของผู้ดูแลระบบ

`deploy/.env` มีค่าลับทั้งหมด ไฟล์นี้ไม่อยู่ใน git ให้เก็บสำเนาไว้ในที่ปลอดภัย ถ้า `SECRET_KEY` เปลี่ยน ทุกคนต้องเข้าสู่ระบบใหม่

## HTTPS

ให้ตัวหน้าส่งต่อมาที่ `127.0.0.1:8080` และส่ง `X-Forwarded-For` เพื่อให้การจำกัด login และบันทึกการใช้งานเห็น IP จริง ตัวอย่างของ Caddy ซึ่งขอใบรับรองให้เอง

```text
judge.example.ac.th {
    header Strict-Transport-Security "max-age=31536000"
    reverse_proxy 127.0.0.1:8080
}
```

ตัวหน้าต้องแทนที่ `X-Forwarded-For` ที่ผู้ใช้ส่งมาเองหรือต่อท้าย (Caddy ทำให้แล้ว) และรับคำขอได้อย่างน้อย 11 MB

## สำรองข้อมูล

```bash
python3 backend/backup.py save --prod --to /srv/judge-backups
python3 backend/backup.py check /srv/judge-backups/judge-YYYYMMDD-HHMMSS
```

แต่ละชุดมีฐานข้อมูล ไฟล์ที่ส่ง และ `manifest.json` ที่มี SHA-256 ของทุกไฟล์ ใช้ได้ขณะระบบทำงาน

- ตั้งเวลาให้รันทุกคืน และคัดลอกออกไปอีกเครื่อง ชุดสำรองมีข้อมูลส่วนตัวและโค้ดของนักศึกษา
- **คำสั่งนี้ไม่ลบชุดเก่า** ถ้าต้องการให้ลบ ใส่ `--keep 30` จะเก็บ 30 ชุดล่าสุดที่คำสั่งนี้สร้างไว้ในโฟลเดอร์นั้น
- Redis ไม่ต้องสำรอง งานที่รอตรวจอยู่ในฐานข้อมูล

## กู้คืน

คำสั่งกู้คืนไม่เขียนทับข้อมูล ปลายทางต้องว่าง จึงซ้อมได้โดยไม่แตะชุดจริง (`COMPOSE_NAME` และ `WEB_PORT` ทำให้เป็นคนละชุด)

```bash
export COMPOSE_NAME=judge-drill WEB_PORT=8081
docker compose -f deploy/compose.yml --env-file deploy/.env up -d --wait db redis
python3 backend/backup.py restore /srv/judge-backups/judge-YYYYMMDD-HHMMSS --prod
docker compose -f deploy/compose.yml --env-file deploy/.env up -d --wait
```

ระบบตรวจว่าไฟล์ทุกไฟล์ที่ฐานข้อมูลอ้างถึงมีครบและเนื้อหาตรงกัน เมื่อซ้อมเสร็จ `docker compose -f deploy/compose.yml --env-file deploy/.env down -v` ลบเฉพาะชุดของ `COMPOSE_NAME` ที่ตั้งไว้ **ตรวจค่านี้ก่อนรันทุกครั้ง**

## อัปเดต

1. สำรองข้อมูล และตรวจชุดสำรองด้วย `check`
2. `git pull` หรือวางโค้ดรุ่นใหม่
3. รันคำสั่ง `build`, `worker.images` และ `up -d --wait` เหมือนตอนติดตั้ง ฐานข้อมูลถูกปรับโครงสร้างก่อน API เริ่ม

ทำเดือนละครั้งแม้โค้ดไม่เปลี่ยน โดยใส่ `--pull --no-cache` หลัง `build` เพื่อรับแพตช์ความปลอดภัยของระบบปฏิบัติการใน image ส่วน base image ล็อกด้วย digest ต้องแก้เองใน `deploy/*.Dockerfile`, `deploy/compose.yml` และ `sandbox/`

## ดูแลระบบ

| ต้องการ | คำสั่ง (ต่อท้าย `docker compose -f deploy/compose.yml --env-file deploy/.env`) |
|---|---|
| ดูสถานะ | `ps` |
| ดู log ของตัวตรวจ | `logs --tail 100 worker` |
| ตั้งรหัสผ่านผู้ดูแลใหม่ | `exec api python reset_password.py` |
| ปิดระบบโดยเก็บข้อมูล | `down` (ห้ามใส่ `-v`) |

บนหน้าเว็บ แถบบนแสดง "ตัวตรวจพร้อม" เมื่อตัวตรวจทำงาน งานที่ส่งระหว่างตัวตรวจปิดจะรอและถูกตรวจเมื่อเปิดอีกครั้ง

## รับได้แค่ไหน

ทดสอบบนเครื่องพัฒนา (Docker Desktop) ให้นักศึกษา 100 คนส่งพร้อมกันก่อนหมดเวลาพร้อมเปิดหน้าเว็บอื่นไปด้วย ภาษาละ 20 คน

| สิ่งที่วัด | ผล |
|---|---|
| รับการส่ง | 100 จาก 100 และตรวจถูกทั้งหมด |
| ผลตรวจคนสุดท้าย | 44 วินาทีหลังส่ง (ตรวจพร้อมกัน 4 งาน) |
| เวลาตอบเมื่อส่งโค้ด | กลาง 42 ms, 95% ไม่เกิน 86 ms |
| เข้าสู่ระบบ | กลาง 208 ms (ช้าโดยตั้งใจ จากการ hash รหัสผ่าน) |
| หน้าอื่น | กลางไม่เกิน 41 ms ช้าสุด 117 ms |

สคริปต์อยู่ใน `backend/tests/load` ใช้กับชุดทดสอบที่ว่างเท่านั้น ผลจะต่างไปตามเครื่องและความยาวของ test case
