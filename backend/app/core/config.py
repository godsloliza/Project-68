from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # hide_input_in_errors: ถ้าค่าผิด ข้อความ error ต้องไม่พิมพ์ค่าลับออกมา
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    secret_key: SecretStr
    database_url: SecretStr
    redis_url: SecretStr
    allowed_origins: list[str]
    cookie_secure: bool = False
    api_docs: bool = False
    demo_mode: bool = False  # แสดงป้ายระบบสาธิต ตั้งโดย backend/demo เท่านั้น
    session_minutes: int = 60 * 8
    # ไฟล์ที่นักศึกษาส่ง ห้ามตั้งเป็นโฟลเดอร์ที่ web server เปิดให้อ่าน
    storage_dir: Path = BACKEND_DIR / "storage"
    # จำนวนงานที่ worker ตรวจพร้อมกัน แต่ละงานใช้ได้ไม่เกิน 2 container
    judge_concurrency: int = Field(default=4, ge=1, le=32)

    @field_validator("secret_key")
    @classmethod
    def secret_key_is_strong(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value()
        if len(key) < 32 or len(set(key)) < 12:
            raise ValueError("SECRET_KEY must be a random value of at least 32 characters")
        return value


settings = Settings()
