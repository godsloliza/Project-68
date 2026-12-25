from app.models.ai_check import AiCheck
from app.models.assignment import (
    Assignment,
    CodeAnalysis,
    ExecutionJob,
    Grade,
    ReferenceFile,
    RubricPreview,
    Schedule,
    Submission,
    SubmissionFile,
    TestCase,
    TestResult,
    TrialRun,
)
from app.models.audit import AuditLog
from app.models.avatar import Avatar
from app.models.course import Course, Enrollment, Section
from app.models.report import Notification, ReportExport, SystemSetting
from app.models.similarity import (
    BaseFile,
    SimilarityDetail,
    SimilarityResult,
    SimilarityRun,
)
from app.models.user import Role, User, user_roles

__all__ = [
    "AiCheck", "Assignment", "AuditLog", "Avatar", "BaseFile", "CodeAnalysis", "Course",
    "Enrollment", "ExecutionJob",
    "Grade", "Notification", "ReferenceFile", "ReportExport", "Role", "RubricPreview",
    "Schedule", "Section", "SimilarityDetail", "SimilarityResult",
    "SimilarityRun", "Submission", "SubmissionFile", "SystemSetting",
    "TestCase", "TestResult", "TrialRun", "User", "user_roles",
]
