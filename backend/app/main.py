from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

from app.api import audit, auth, courses, dashboard, users
from app.core.config import settings
from app.services.courses import Forbidden, NotFound
from app.services.rate_limit import TooManyAttempts

app = FastAPI(title="Online Judge")
for module in (auth, users, courses, dashboard, audit):
    app.include_router(module.router)


@app.middleware("http")
async def check_origin(request: Request, call_next):
    """กัน CSRF: คำขอที่เปลี่ยนข้อมูลต้องมาจากหน้าเว็บของเราเท่านั้น"""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("origin") not in settings.allowed_origins:
            return JSONResponse({"detail": "คำขอมาจากเว็บไซต์ที่ไม่ได้รับอนุญาต"}, 403)
    return await call_next(request)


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


@app.exception_handler(TooManyAttempts)
async def too_many_attempts(_request: Request, error: TooManyAttempts):
    minutes = -(-error.retry_after // 60)
    return JSONResponse(
        {"detail": f"ลองผิดหลายครั้งเกินไป กรุณารออีกประมาณ {minutes} นาที"},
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
