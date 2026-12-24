from pydantic import BaseModel

from app.schemas.course import CourseOut


class DashboardOut(BaseModel):
    stats: dict[str, int]
    courses: list[CourseOut]
