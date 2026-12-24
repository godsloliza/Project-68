"""ชั้นนอกสุดของ API: จำกัดขนาดคำขอและใส่ header ความปลอดภัยทุกคำตอบ"""
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# ไฟล์ที่ส่งจำกัดที่ 10 MB อยู่แล้ว ส่วนเกินคือหัวของ multipart
MAX_BODY_BYTES = 11 * 1024 * 1024

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    # คำตอบของ API เป็นข้อมูล ไม่ใช่หน้าเว็บ ถ้าถูกเปิดตรง ๆ ต้องไม่โหลดหรือรันอะไร
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}


class TooLarge(Exception):
    pass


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

        length = Headers(scope=scope).get("content-length", "0")
        if not length.isdecimal() or int(length) > MAX_BODY_BYTES:
            refused = JSONResponse({"detail": "คำขอมีขนาดใหญ่เกินไป"}, 413)
            await refused(scope, receive, guarded_send)
            return

        received = 0

        async def guarded_receive() -> Message:
            # คำขอแบบ chunked ไม่บอกขนาดล่วงหน้า จึงต้องนับเอง
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                raise TooLarge
            return message

        await self.app(scope, guarded_receive, guarded_send)
