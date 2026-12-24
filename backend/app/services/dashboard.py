from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Assignment, Enrollment, Role, User, user_roles
from app.schemas.common import PageParams
from app.schemas.dashboard import DashboardOut
from app.services.courses import course_out, visible_courses
from app.services.pagination import paginate

LATEST_COURSES = PageParams(limit=5)


def build(db: Session, user: User) -> DashboardOut:
    courses, course_count = paginate(db, visible_courses(user), LATEST_COURSES)
    course_ids = visible_courses(user).order_by(None).with_only_columns(
        visible_courses(user).selected_columns.id
    )
    in_my_courses = Assignment.course_id.in_(course_ids)

    def count(stmt) -> int:
        return db.scalar(stmt) or 0

    stats = {
        "courses": course_count,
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
        stats["students"] = count(
            select(func.count(Enrollment.user_id.distinct())).where(
                Enrollment.course_id.in_(course_ids)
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
    return DashboardOut(stats=stats, courses=[course_out(user, c) for c in courses])
