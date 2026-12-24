from pydantic import BaseModel

from app.schemas.course import SectionOut


class DashboardOut(BaseModel):
    stats: dict[str, int]
    sections: list[SectionOut]
