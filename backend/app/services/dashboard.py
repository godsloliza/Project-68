from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Enrollment, Role, User, user_roles
from app.schemas.common import PageParams
from app.schemas.dashboard import DashboardOut
from app.services import ai_checks, reports, similarity
from app.services.assignments import list_assignments
from app.services.courses import list_sections, visible_courses, visible_sections
from app.services.submissions import latest_counts

LATEST_SECTIONS = PageParams(limit=5)
COUNT_ONLY = PageParams(limit=1)


def build(db: Session, user: User) -> DashboardOut:
    sections, _ = list_sections(db, user, LATEST_SECTIONS)

    def count(stmt) -> int:
        return db.scalar(stmt) or 0

    def assignments(state: str | None = None) -> int:
        return list_assignments(db, user, COUNT_ONLY, state=state)[1]

    courses = visible_courses(user).order_by(None).subquery()
    stats = {
        "courses": count(select(func.count()).select_from(courses)),
        "assignments": assignments(),
        **latest_counts(db, user),
    }
    if user.role == "student":
        stats["todo"] = assignments("todo")
        stats["submitted"] = assignments("submitted")
        stats["missed"] = assignments("missed")
    elif user.role == "teacher":
        mine = visible_sections(user).subquery()
        stats["students"] = count(
            select(func.count(Enrollment.user_id.distinct())).where(
                Enrollment.section_id.in_(select(mine.c.id))
            )
        )
        stats["drafts"] = assignments("draft")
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
    return DashboardOut(
        stats=stats, sections=sections, work=reports.totals(db, user),
        trend=reports.trend(db, user), scores=reports.latest_scores(db, user),
        similarity=None if user.role == "student" else similarity.totals(db, user),
        ai=None if user.role == "student" else ai_checks.summary(db, user))
