from typing import Annotated, Any

from fastapi import Path, Query
from pydantic import BaseModel, ConfigDict, model_validator

MAX_PAGE_SIZE = 100
MAX_ID = 2**31 - 1  # ชนิด integer ของ PostgreSQL ค่าที่เกินนี้ทำให้ฐานข้อมูล error

Id = Annotated[int, Path(ge=1, le=MAX_ID)]
Search = Annotated[str, Query(max_length=100, pattern=r"^[^\x00]*$")]


class InputModel(BaseModel):
    """ฐานของข้อมูลที่รับจากผู้ใช้"""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def no_null_characters(cls, data: Any) -> Any:
        # PostgreSQL เก็บอักขระ NUL ในข้อความไม่ได้
        if isinstance(data, dict) and any(
            isinstance(value, str) and "\x00" in value for value in data.values()
        ):
            raise ValueError("text must not contain null characters")
        return data


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class PageParams(BaseModel):
    limit: int = 20
    offset: int = 0


def page_params(
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)
