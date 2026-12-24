"""รหัสผ่านและ session token"""
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings
from app.core.redis import redis_client

ALGORITHM = "HS256"
BCRYPT_ROUNDS = 12
MAX_PASSWORD_BYTES = 72  # bcrypt รับได้ไม่เกินนี้


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


# ใช้เทียบเมื่อไม่พบบัญชี เวลาตอบจะได้ไม่บอกว่าอีเมลใดมีอยู่ในระบบ
_DUMMY_HASH = hash_password(uuid.uuid4().hex)

# ตัดตัวที่อ่านสับสนออก เหลือ 32 ตัว: 12 ตำแหน่ง = 60 บิต
_TEMPORARY_ALPHABET = "23456789abcdefghjkmnpqrstuvwxyzA"


def temporary_password() -> str:
    letters = "".join(secrets.choice(_TEMPORARY_ALPHABET) for _ in range(12))
    return "-".join((letters[:4], letters[4:8], letters[8:]))


def verify_password(password: str, hashed: str | None) -> bool:
    raw = password.encode()
    too_long = len(raw) > MAX_PASSWORD_BYTES
    matches = bcrypt.checkpw(raw[:MAX_PASSWORD_BYTES], (hashed or _DUMMY_HASH).encode())
    return matches and hashed is not None and not too_long


@dataclass(frozen=True)
class SessionToken:
    user_id: int
    version: int
    token_id: str
    expires_at: datetime


def create_token(user_id: int, version: int) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "ver": version,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=settings.session_minutes),
    }
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=ALGORITHM)


def read_token(token: str) -> SessionToken | None:
    """คืน None ถ้า token ปลอม หมดอายุ หรือถูกออกจากระบบไปแล้ว"""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "jti", "exp"]},
        )
        session = SessionToken(
            user_id=int(payload["sub"]),
            version=int(payload["ver"]),
            token_id=payload["jti"],
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        )
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None
    if redis_client.exists(_revoked_key(session.token_id)):
        return None
    return session


def revoke_token(session: SessionToken) -> None:
    seconds = int((session.expires_at - datetime.now(UTC)).total_seconds()) + 1
    if seconds > 0:
        redis_client.set(_revoked_key(session.token_id), "1", ex=seconds)


def _revoked_key(token_id: str) -> str:
    return f"session:revoked:{token_id}"
