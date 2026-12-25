"""จำกัดจำนวนครั้งที่ลองผิดด้วยตัวนับใน Redis

นับก่อนตรวจรหัสผ่านเสมอ คำขอที่ส่งมาพร้อมกันจำนวนมากจึงหลบตัวนับไม่ได้
"""
import hashlib
from dataclasses import dataclass

from app.core.redis import redis_client

WINDOW_SECONDS = 15 * 60

_count = redis_client.register_script("""
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {n, redis.call('TTL', KEYS[1])}
""")
_uncount = redis_client.register_script("""
if redis.call('EXISTS', KEYS[1]) == 1 then return redis.call('DECR', KEYS[1]) end
return 0
""")


class TooManyAttempts(Exception):
    def __init__(self, retry_after: int, first: bool, message: str):
        self.retry_after = max(retry_after, 1)
        self.message = message
        self.first = first  # ครั้งแรกที่เกิน ใช้เพื่อบันทึก audit เพียงครั้งเดียว


@dataclass(frozen=True)
class Limit:
    key: str
    maximum: int
    reset_on_success: bool = True
    message: str = "ลองผิดหลายครั้งเกินไป"


def attempt(limits: list[Limit]) -> None:
    for limit in limits:
        count, ttl = _count(keys=[limit.key], args=[WINDOW_SECONDS])
        if count > limit.maximum:
            raise TooManyAttempts(ttl, first=count == limit.maximum + 1, message=limit.message)


def succeeded(limits: list[Limit]) -> None:
    for limit in limits:
        if limit.reset_on_success:
            redis_client.delete(limit.key)
        else:
            _uncount(keys=[limit.key])


def _account_key(email: str) -> str:
    return hashlib.sha256(email.encode()).hexdigest()


def login_limits(email: str, ip: str) -> list[Limit]:
    account = _account_key(email)
    return [
        Limit(f"limit:login:{account}:{ip}", 5),
        Limit(f"limit:login-account:{account}", 30),
        # ห้องเรียนมักใช้ IP เดียวกัน จึงตั้งไว้สูงกว่า
        Limit(f"limit:login-ip:{ip}", 100, reset_on_success=False),
    ]


def avatar_limits(user_id: int) -> list[Limit]:
    return [Limit(f"limit:avatar:{user_id}", 30, message="เปลี่ยนรูปบ่อยเกินไป")]


def password_limits(user_id: int) -> list[Limit]:
    return [Limit(f"limit:password:{user_id}", 5)]


def clear_account(email: str, user_id: int) -> None:
    """ล้างตัวนับของบัญชีเดียว จากทุก IP"""
    account = _account_key(email)
    keys = [f"limit:login-account:{account}", f"limit:password:{user_id}"]
    keys += redis_client.scan_iter(f"limit:login:{account}:*")
    redis_client.delete(*keys)


def join_limits(user_id: int) -> list[Limit]:
    return [Limit(f"limit:join:{user_id}", 10)]


def submit_limits(user_id: int, maximum: int) -> list[Limit]:
    """นับทุกครั้งที่ส่ง ไม่ว่าจะสำเร็จหรือไม่"""
    return [Limit(f"limit:submit:{user_id}", maximum, message="ส่งโค้ดบ่อยเกินไป")]


def export_limits(user_id: int) -> list[Limit]:
    return [Limit(f"limit:export:{user_id}", 30, message="ขอไฟล์รายงานบ่อยเกินไป")]
