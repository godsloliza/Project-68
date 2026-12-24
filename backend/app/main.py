from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

from app.api import (
    assignments,
    audit,
    auth,
    courses,
    dashboard,
    judging,
    notifications,
    reports,
    sections,
    similarity,
    submissions,
    system_settings,
    users,
)
from app.core.config import settings
from app.core.guard import GuardMiddleware
from app.services.courses import Forbidden, NotFound, Rejected
from app.services.csv_files import BadFile
from app.services.rate_limit import TooManyAttempts
from app.services.uploads import BadUpload
from app.services.user_import import InvalidRows
from app.services.users import EmailTaken, StudentCodeTaken

app = FastAPI(
    title="Online Judge",
    # เอกสาร API บอกทุก endpoint จึงปิดไว้ เปิดด้วย API_DOCS=true ตอนพัฒนา
    openapi_url="/api/openapi.json" if settings.api_docs else None,
)
for module in (
    auth, users, courses, sections, assignments, submissions, judging, similarity, dashboard,
    audit, reports, notifications, system_settings,
):
    app.include_router(module.router)


@app.middleware("http")
async def check_origin(request: Request, call_next):
    """กัน CSRF: คำขอที่เปลี่ยนข้อมูลต้องมาจากหน้าเว็บของเราเท่านั้น"""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("origin") not in settings.allowed_origins:
            return JSONResponse({"detail": "คำขอมาจากเว็บไซต์ที่ไม่ได้รับอนุญาต"}, 403)
    return await call_next(request)


app.add_middleware(GuardMiddleware)  # เพิ่มหลังสุดจึงอยู่ชั้นนอกสุด


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError):
    # ตัด input ออก เพราะอาจเป็นรหัสผ่าน
    problems = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in error.errors()]
    return JSONResponse({"detail": problems}, 422)


@app.exception_handler(NotFound)
async def not_found(_request: Request, _error: NotFound):
    return JSONResponse({"detail": "ไม่พบข้อมูล"}, 404)


@app.exception_handler(Forbidden)
async def forbidden(_request: Request, _error: Forbidden):
    return JSONResponse({"detail": "ไม่มีสิทธิ์เข้าถึงข้อมูลนี้"}, 403)


@app.exception_handler(Rejected)
async def rejected(_request: Request, error: Rejected):
    return JSONResponse({"detail": str(error)}, 409)


@app.exception_handler(EmailTaken)
async def email_taken(_request: Request, _error: EmailTaken):
    return JSONResponse({"detail": "อีเมลนี้มีบัญชีอยู่แล้ว"}, 409)


@app.exception_handler(StudentCodeTaken)
async def student_code_taken(_request: Request, _error: StudentCodeTaken):
    return JSONResponse({"detail": "รหัสนักศึกษานี้มีผู้ใช้แล้ว"}, 409)


@app.exception_handler(BadFile)
async def bad_file(_request: Request, error: BadFile):
    return JSONResponse({"detail": str(error)}, 400)


@app.exception_handler(BadUpload)
async def bad_upload(_request: Request, error: BadUpload):
    return JSONResponse({"detail": str(error)}, error.status)


@app.exception_handler(InvalidRows)
async def invalid_rows(_request: Request, _error: InvalidRows):
    detail = "ไฟล์มีแถวที่ไม่ถูกต้อง จึงยังไม่ได้บันทึกข้อมูลใด กรุณาตรวจไฟล์อีกครั้ง"
    return JSONResponse({"detail": detail}, 409)


@app.exception_handler(TooManyAttempts)
async def too_many_attempts(_request: Request, error: TooManyAttempts):
    minutes = -(-error.retry_after // 60)
    return JSONResponse(
        {"detail": f"{error.message} กรุณารออีกประมาณ {minutes} นาที"},
        429,
        headers={"Retry-After": str(error.retry_after)},
    )


@app.exception_handler(RedisError)
async def redis_unavailable(_request: Request, _error: RedisError):
    # ตรวจ token และจำกัดการ login ไม่ได้ จึงปฏิเสธไว้ก่อน
    return JSONResponse({"detail": "ระบบไม่พร้อมใช้งานชั่วคราว"}, 503)


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
