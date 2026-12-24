from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Assignment, Enrollment, Role, User, user_roles
from app.schemas.common import PageParams
from app.schemas.dashboard import DashboardOut
from app.services.courses import list_sections, visible_courses, visible_sections

LATEST_SECTIONS = PageParams(limit=5)


def build(db: Session, user: User) -> DashboardOut:
    sections, _ = list_sections(db, user, LATEST_SECTIONS)
    courses = visible_courses(user).order_by(None).subquery()
    in_my_courses = Assignment.course_id.in_(select(courses.c.id))

    def count(stmt) -> int:
        return db.scalar(stmt) or 0

    stats = {
        "courses": count(select(func.count()).select_from(courses)),
        "assignments": count(select(func.count(Assignment.id)).where(in_my_courses)),
    }
    if user.role == "student":
        stats["open_assignments"] = count(
            select(func.count(Assignment.id)).where(
                in_my_courses,
                Assignment.deadline.is_(None) | (Assignment.deadline > func.now()),
            )
        )
    elif user.role == "teacher":
        mine = visible_sections(user).subquery()
        stats["students"] = count(
            select(func.count(Enrollment.user_id.distinct())).where(
                Enrollment.section_id.in_(select(mine.c.id))
            )
        )
    else:
        by_role = dict(
            db.execute(
                select(Role.name, func.count(user_roles.c.user_id))
                .outerjoin(user_roles, user_roles.c.role_id == Role.id)
                .group_by(Role.name)
            ).all()
        )
        stats |= {f"{name}_accounts": total for name, total in by_role.items()}
        stats["disabled_accounts"] = count(
            select(func.count(User.id)).where(User.is_active.is_(False))
        )
    return DashboardOut(stats=stats, sections=sections)
