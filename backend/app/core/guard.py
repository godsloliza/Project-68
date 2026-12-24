"""ชั้นนอกสุดของ API: กัน CSRF จำกัดขนาดคำขอ และใส่ header ความปลอดภัยทุกคำตอบ

เขียนเป็น ASGI ตรง ๆ เพราะ @app.middleware("http") ห่อข้อผิดพลาดระหว่างอ่านคำขอ จน 413 กลายเป็น 500
"""
from fastapi import HTTPException
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

# ไฟล์ที่ส่งจำกัดที่ 10 MB อยู่แล้ว ส่วนเกินคือหัวของ multipart
MAX_BODY_BYTES = 11 * 1024 * 1024
TOO_LARGE = "คำขอมีขนาดใหญ่เกินไป"

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    # คำตอบของ API เป็นข้อมูล ไม่ใช่หน้าเว็บ ถ้าถูกเปิดตรง ๆ ต้องไม่โหลดหรือรันอะไร
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}


class GuardMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def guarded_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in HEADERS.items():
                    headers.setdefault(name, value)
                if scope["path"] == "/docs":  # มีเฉพาะเมื่อเปิด API_DOCS
                    del headers["Content-Security-Policy"]
            await send(message)

        request = Headers(scope=scope)
        # กัน CSRF: คำขอที่เปลี่ยนข้อมูลต้องมาจากหน้าเว็บของเราเท่านั้น
        if (scope["method"] not in ("GET", "HEAD", "OPTIONS")
                and request.get("origin") not in settings.allowed_origins):
            refused = JSONResponse({"detail": "คำขอมาจากเว็บไซต์ที่ไม่ได้รับอนุญาต"}, 403)
            await refused(scope, receive, guarded_send)
            return
        length = request.get("content-length", "0")
        if not length.isdecimal() or int(length) > MAX_BODY_BYTES:
            refused = JSONResponse({"detail": TOO_LARGE}, 413)
            await refused(scope, receive, guarded_send)
            return

        received = 0

        async def guarded_receive() -> Message:
            # คำขอแบบ chunked ไม่บอกขนาดล่วงหน้า จึงต้องนับเอง
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                # HTTPException: ตัวอ่าน JSON, multipart และ stream ปล่อยผ่านจนกลายเป็น 413
                raise HTTPException(413, TOO_LARGE)
            return message

        await self.app(scope, guarded_receive, guarded_send)
