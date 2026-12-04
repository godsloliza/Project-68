from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from course_schemas import (
    CourseIn, CourseOut, ProblemIn, ProblemOut, TestCaseIn, TestCaseOut,
)
from database import get_db
from models import Course, Enrollment, Problem, TestCase, User
from security import get_current_user, require_role

router = APIRouter(prefix="/api")


def get_course_or_404(db: Session, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


def can_manage(user: User, course: Course) -> bool:
    return user.role == "admin" or course.teacher_id == user.id


def can_view(db: Session, user: User, course: Course) -> bool:
    if can_manage(user, course):
        return True
    enrolled = db.scalar(
        select(Enrollment).where(
            Enrollment.course_id == course.id, Enrollment.user_id == user.id
        )
    )
    return enrolled is not None


def get_problem_or_404(db: Session, problem_id: int) -> Problem:
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    return problem


# ---------- รายวิชา ----------

@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(
    data: CourseIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("teacher", "admin")),
):
    course = Course(code=data.code, name=data.name, teacher_id=user.id)
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@router.get("/courses", response_model=list[CourseOut])
def list_courses(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    if user.role == "admin":
        stmt = select(Course)
    elif user.role == "teacher":
        stmt = select(Course).where(Course.teacher_id == user.id)
    else:
        stmt = (
            select(Course)
            .join(Enrollment, Enrollment.course_id == Course.id)
            .where(Enrollment.user_id == user.id)
        )
    return list(db.scalars(stmt))



@router.post("/courses/{course_id}/enroll", status_code=201)
def enroll(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("student")),
):
    course = get_course_or_404(db, course_id)
    exists = db.scalar(
        select(Enrollment).where(
            Enrollment.course_id == course.id, Enrollment.user_id == user.id
        )
    )
    if exists:
        raise HTTPException(status_code=409, detail="Already enrolled")
    db.add(Enrollment(course_id=course.id, user_id=user.id))
    db.commit()
    return {"detail": "Enrolled"}


# ---------- โจทย์ ----------

@router.post(
    "/courses/{course_id}/problems", response_model=ProblemOut, status_code=201
)
def create_problem(
    course_id: int,
    data: ProblemIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("teacher", "admin")),
):
    course = get_course_or_404(db, course_id)
    if not can_manage(user, course):
        raise HTTPException(status_code=403, detail="Not your course")
    problem = Problem(course_id=course.id, **data.model_dump())
    db.add(problem)
    db.commit()
    db.refresh(problem)
    return problem


@router.get("/courses/{course_id}/problems", response_model=list[ProblemOut])
def list_problems(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = get_course_or_404(db, course_id)
    if not can_view(db, user, course):
        raise HTTPException(status_code=403, detail="Permission denied")
    return list(db.scalars(select(Problem).where(Problem.course_id == course.id)))


@router.get("/problems/{problem_id}", response_model=ProblemOut)
def get_problem(
    problem_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    problem = get_problem_or_404(db, problem_id)
    if not can_view(db, user, get_course_or_404(db, problem.course_id)):
        raise HTTPException(status_code=403, detail="Permission denied")
    return problem


# ---------- test case ----------

@router.post(
    "/problems/{problem_id}/test-cases", response_model=TestCaseOut, status_code=201
)
def create_test_case(
    problem_id: int,
    data: TestCaseIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("teacher", "admin")),
):
    problem = get_problem_or_404(db, problem_id)
    if not can_manage(user, get_course_or_404(db, problem.course_id)):
        raise HTTPException(status_code=403, detail="Not your course")
    tc = TestCase(problem_id=problem.id, **data.model_dump())
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return tc


@router.get("/problems/{problem_id}/test-cases", response_model=list[TestCaseOut])
def list_test_cases(
    problem_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    problem = get_problem_or_404(db, problem_id)
    course = get_course_or_404(db, problem.course_id)
    if not can_view(db, user, course):
        raise HTTPException(status_code=403, detail="Permission denied")

    cases = list(
        db.scalars(select(TestCase).where(TestCase.problem_id == problem.id))
    )
    if can_manage(user, course):
        return cases
    # นักศึกษา: เห็นรายละเอียดเฉพาะแบบเปิดเผย ส่วนแบบซ่อนไม่ส่งข้อมูลเลย
    return [
        TestCaseOut(
            id=c.id,
            problem_id=c.problem_id,
            input_data=None if c.is_hidden else c.input_data,
            expected_output=None if c.is_hidden else c.expected_output,
            is_hidden=c.is_hidden,
        )
        for c in cases
    ]