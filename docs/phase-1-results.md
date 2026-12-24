# ผลการทดลอง Phase 1: Sandbox และ JPlag

ทดลองเมื่อ 24 ธันวาคม 2026 บน branch `phase-1-spike` ต้นแบบ `sandbox/run_sandbox.py` ถูกแทนด้วย `backend/worker` ใน Phase 5 ดูไฟล์เดิมได้จาก branch นั้น

**สรุป:** รันโค้ด Python และ C ใน Docker ภายใต้ข้อจำกัดที่กำหนดได้ และตัวอย่างทั้ง 21 ตัวให้ผลตรงตามคาด JPlag อ่านโค้ดได้ครบ 5 ภาษา จับการเปลี่ยนชื่อตัวแปรได้ และให้เลขบรรทัดที่ตรงกันของทั้งสองไฟล์ ข้อจำกัดหลักคือไวยากรณ์รุ่นใหม่ของ C#, C++ และ Python ซึ่ง JPlag อ่านไม่ได้หรืออ่านได้ไม่ครบ

## 1. สภาพเครื่อง

| รายการ | ค่าที่พบ |
|---|---|
| Windows | Windows 10 Education 10.0.19045 (build 19045.6456) |
| CPU / RAM | Ryzen 5 5600X, 6 คอร์ 12 เธรด / 32 GB |
| พื้นที่ว่าง | C: 186.6 GB |
| WSL | 3.0.5.0, เคอร์เนล 6.18.58.1, WSL2 |
| Docker | Docker Desktop 4.100.1, Engine 29.9.3, Linux containers |
| ทรัพยากรที่ Docker ใช้ได้ | 12 CPU, 16.7 GB, cgroup v2 |
| Docker Compose | 5.7.1 |
| Git / Python / Node | 2.56.1 / 3.15.2 / 26.13.1 |
| Java บนเครื่อง | ไม่มี และไม่ต้องติดตั้ง เพราะ JPlag รันใน container |

## 2. Sandbox

### วิธีทำงาน

1. คอมไพล์หนึ่งครั้งใน container ของตัวเอง แล้วดึงไฟล์ผลลัพธ์ออกมา
2. แต่ละ test case รันใน container ใหม่ ข้อมูลจาก test ก่อนหน้าจึงไม่ตกค้าง
3. ส่งโค้ดและ input ผ่าน stdin โดยไม่ mount โฟลเดอร์ของเครื่อง
4. เทียบคำตอบนอก container ส่วนคำตอบที่ถูกต้องไม่เคยเข้าไปใน container โปรแกรมนักศึกษาเห็นเฉพาะ input ของ test ที่กำลังรัน

ข้อจำกัดที่ใช้: `--network none`, `--memory 256m`, `--memory-swap 256m`, `--cpus 1`, `--pids-limit 64`, `--read-only`, tmpfs `/work` 32 MB, `--ipc none`, `--cap-drop ALL`, `--security-opt no-new-privileges`, ผู้ใช้ที่ไม่ใช่ root, 2 วินาทีต่อ test, 60 วินาทีรวม และ output 1 MB ซึ่งนับระหว่างอ่าน เวลาคอมไพล์จำกัดที่ 10 วินาที (ค่านี้ผมกำหนดเอง)

### ผลการทดสอบ

รันพร้อมกัน 4 งาน เวลาเป็นวินาที

| ตัวอย่าง | คาดไว้ | ผลจริง | ตรงกัน | test ที่นานที่สุด | รวมทั้งงาน |
|---|---|---|---|---|---|
| `python/accepted.py` | ACCEPTED | ACCEPTED | ผ่าน | 0.26 | 6.59 |
| `python/wrong_answer.py` | WRONG_ANSWER | WRONG_ANSWER | ผ่าน | 0.24 | 6.67 |
| `python/compile_error.py` | COMPILE_ERROR | COMPILE_ERROR | ผ่าน | 0.00 | 1.64 |
| `python/runtime_error.py` | RUNTIME_ERROR | RUNTIME_ERROR | ผ่าน | 0.64 | 4.18 |
| `python/infinite_loop.py` | TIME_LIMIT | TIME_LIMIT | ผ่าน | 2.02 | 5.56 |
| `python/memory_hog.py` | MEMORY_LIMIT | MEMORY_LIMIT | ผ่าน | 0.81 | 4.15 |
| `python/fork_bomb.py` | TIME_LIMIT | TIME_LIMIT | ผ่าน | 2.04 | 6.33 |
| `python/endless_output.py` | OUTPUT_LIMIT | OUTPUT_LIMIT | ผ่าน | 0.24 | 3.91 |
| `python/network.py` | ACCEPTED | ACCEPTED | ผ่าน | 0.42 | 4.02 |
| `python/write_root.py` | ACCEPTED | ACCEPTED | ผ่าน | 0.24 | 3.64 |
| `c/accepted.c` | ACCEPTED | ACCEPTED | ผ่าน | 0.28 | 6.91 |
| `c/wrong_answer.c` | WRONG_ANSWER | WRONG_ANSWER | ผ่าน | 0.41 | 7.22 |
| `c/compile_error.c` | COMPILE_ERROR | COMPILE_ERROR | ผ่าน | 0.00 | 0.99 |
| `c/runtime_error.c` | RUNTIME_ERROR | RUNTIME_ERROR | ผ่าน | 0.31 | 3.70 |
| `c/infinite_loop.c` | TIME_LIMIT | TIME_LIMIT | ผ่าน | 2.02 | 5.67 |
| `c/memory_hog.c` | MEMORY_LIMIT | MEMORY_LIMIT | ผ่าน | 0.89 | 5.04 |
| `c/fork_bomb.c` | TIME_LIMIT | TIME_LIMIT | ผ่าน | 2.02 | 6.64 |
| `c/endless_output.c` | OUTPUT_LIMIT | OUTPUT_LIMIT | ผ่าน | 0.22 | 3.96 |
| `c/network.c` | ACCEPTED | ACCEPTED | ผ่าน | 0.19 | 3.89 |
| `c/write_root.c` | ACCEPTED | ACCEPTED | ผ่าน | 0.17 | 2.94 |
| `python/slow_tests.py (8 s total)` | TOTAL_TIMEOUT | TOTAL_TIMEOUT | ผ่าน | 1.16 | 8.53 |

- `network` และ `write_root` ได้ ACCEPTED เมื่อโปรแกรมพิมพ์ว่าถูกปิดกั้นทุกทาง
- `write_root` ลองเขียนในโฟลเดอร์ที่ผู้ใช้เป็นเจ้าของด้วย และได้ `EROFS` จึงยืนยันว่า `--read-only` ทำงานจริง
- หลังทดสอบไม่มี container ค้าง
- เมื่อ kill ตัว runner กลางคัน container หายไปเองใน 76 วินาที

### สิ่งที่แก้ระหว่างทดลอง

รอบแรกได้ตรงตามคาด 18 จาก 21

- `write_root` ทั้งสองภาษา: ผมคาดรหัส error ของ `/dev/shm` ผิด โฟลเดอร์นี้ไม่มีอยู่ใน container จึงได้ `ENOENT` การเขียนไม่สำเร็จทุกจุดตั้งแต่รอบแรก
- ตัวทดสอบเวลารวม: ตั้งงบ 5 วินาทีสั้นเกินไป จึงเปลี่ยนเป็น `slow_tests.py` ที่งบ 8 วินาที เพดาน 60 วินาทีใช้โค้ดเดียวกัน แต่ยังไม่ได้ทดสอบที่ค่าเต็ม
- `endless_output` ใช้เวลาเก็บกวาด 17-18 วินาที แก้โดยปิด docker client ก่อนลบ container เหลือประมาณ 4 วินาที

### ข้อจำกัดที่พบ

- **เวลาที่วัดรวมเวลาของ `docker exec`** โปรแกรม C สั้นๆ วัดได้ 0.2-0.4 วินาที เวลาที่โปรแกรมใช้ได้จริงจึงน้อยกว่า 2 วินาทีเล็กน้อย
- **แต่ละ test ใช้เวลารวมประมาณ 2 วินาที** เพราะสร้าง container ใหม่ทุกครั้ง เพดาน 60 วินาทีจึงรองรับประมาณ 25 test ต่อการส่งหนึ่งครั้งบนเครื่องนี้
- **fork bomb แสดงเป็น TIME_LIMIT** ระบบกันได้ แต่ไม่ได้บอกนักศึกษาว่าเกิดจากการสร้าง process มากเกินไป
- **container ใช้เคอร์เนลร่วมกับ VM ของ Docker** ช่องโหว่ระดับเคอร์เนลยังเป็นความเสี่ยงที่เหลืออยู่
- **ตัวที่สั่ง Docker ได้มีสิทธิ์สูงมาก** จึงควรแยก worker ออกจาก web server
- ยังไม่ได้ทดสอบ C++, Java และ C# ใน sandbox รวมถึงไฟล์ ZIP

## 3. JPlag

ใช้ JPlag v6.3.0 ซึ่งเป็น release ล่าสุดใน GitHub (11 ธันวาคม 2025) และต้องใช้ Java 25 ไฟล์ jar ตรวจ SHA-256 ตอน build

### ความคล้ายของแต่ละคู่

ค่าที่แสดงคือ average similarity ที่ค่าเริ่มต้นของ JPlag

| ภาษา | อ่านโค้ด | ต้นฉบับ กับ เปลี่ยนชื่อ | ต้นฉบับ กับ เขียนเอง | เปลี่ยนชื่อ กับ เขียนเอง | บรรทัดที่ตรงกัน |
|---|---|---|---|---|---|
| Java | ได้ทั้ง 3 ไฟล์ | 100% | 0% | 0% | อ่านได้: 1-49 คู่กับ 1-49 |
| C++ | ได้ทั้ง 3 ไฟล์ | 100% | 0% | 0% | อ่านได้: 5-48 คู่กับ 5-48 |
| C | ได้ทั้ง 3 ไฟล์ | 100% | 0% | 0% | อ่านได้: 3-46 คู่กับ 3-46 |
| C# | ได้ทั้ง 3 ไฟล์ | 100% | 0% | 0% | อ่านได้: 1-48 คู่กับ 1-48 |
| Python | ได้ทั้ง 3 ไฟล์ | 100% | 0% | 0% | อ่านได้: 1-41 คู่กับ 1-41 |

ตัวเลข 100% และ 0% ชัดเจนเพราะตัวอย่างเล็กและตั้งใจเขียนให้ต่างกันมาก ยังใช้กำหนดเกณฑ์ตัดสินการลอกไม่ได้ ต้องทดลองกับงานจริงของนักศึกษาก่อน

### ไวยากรณ์รุ่นใหม่

| ภาษา | สถานะ | syntax error | token | error แรก |
|---|---|---|---|---|
| C# | `CANNOT_PARSE` | 6 | - | `line 4:20 mismatched input '(' expecting {'where', '{', ':',` |
| C++ | `CANNOT_PARSE` | 8 | - | `line 12:19 no viable alternative at input 'structPoint{intx,` |
| Python | `PARSED_WITH_ERRORS` | 22 | 25 | `line 3:5 no viable alternative at input 'Number'` |

ไฟล์ทดสอบใช้ C# 11-12, C++20 และ Python 3.10-3.12 ไฟล์ C++ และ Python รันได้จริงใน sandbox ส่วนไฟล์ C# ทั้งหมดยังไม่ได้ยืนยันด้วยคอมไพเลอร์ C# เพราะเครื่องนี้ไม่มี .NET image

### ข้อจำกัดที่พบ

- **Python เสี่ยงที่สุด:** JPlag รับไฟล์ที่อ่านได้ไม่ครบ จบด้วย exit 0 และไม่ใส่ไฟล์นั้นใน `failedSubmissions` ค่าความคล้ายจึงอาจต่ำเกินจริงโดยไม่มีคำเตือนในไฟล์ผลลัพธ์ ระบบต้องอ่าน log ด้วย ซึ่ง `run_jplag.py` ทำแล้วและแสดงเป็น `PARSED_WITH_ERRORS`
- **C# และ C++** ไฟล์ที่อ่านไม่ได้จะถูกตัดออกจากการเปรียบเทียบ ระบบต้องแสดงให้อาจารย์เห็นว่างานใดไม่ได้ตรวจ
- ถ้าเหลืองานที่อ่านได้ไม่ถึง 2 งาน JPlag จบด้วย exit 1 และไม่มีไฟล์ผลลัพธ์
- Java ต้องใช้ image แบบ JDK เมื่อใช้ JRE ได้ `Not enough valid submissions! (found 0 valid submissions)`
- JPlag ระบุว่ารองรับ C# 6, C++14, C11 และ Python 3.6

### ข้อตัดสินใจเรื่องเวอร์ชันภาษา

วันที่ 24 ธันวาคม 2026 เจ้าของโปรเจกต์เลือก **ไม่จำกัด** เวอร์ชันภาษาที่นักศึกษาใช้ ระบบจึงต้องทำดังนี้

- คอมไพล์และรันด้วยมาตรฐานภาษารุ่นใหม่
- แสดง **"วิเคราะห์ไม่ได้"** เมื่อ JPlag อ่านไฟล์ไม่ได้ (`CANNOT_PARSE`)
- แสดง **"ตรวจได้ไม่ครบ"** เมื่อ JPlag อ่านได้บางส่วน (`PARSED_WITH_ERRORS`)
- ไม่แสดงสองกรณีนี้เป็นความคล้าย 0%

## 4. คำสั่งสำหรับทำซ้ำ

รันจากโฟลเดอร์หลักของโปรเจกต์ โดยเปิด Docker Desktop ไว้

```powershell
docker build -t oj-sandbox-python sandbox/python
docker build -t oj-sandbox-c-cpp sandbox/c-cpp
docker build -t oj-jplag sandbox/jplag
python sandbox/run_sandbox.py samples --json sandbox/results/sandbox.json
python sandbox/jplag/run_jplag.py --json sandbox/results/jplag.json
docker ps -a --filter "label=online-judge.sandbox=1"
```

คำสั่งสุดท้ายต้องไม่แสดง container ใดๆ รายละเอียดของทุก test อยู่ใน `sandbox/results/`
