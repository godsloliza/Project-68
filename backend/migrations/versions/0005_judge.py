"""judge: การจองงานตรวจ, ผลราย test case, คะแนน และการทดลองรันของผู้สอน

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

Time = sa.DateTime(timezone=True)


def column(name, type_, default):
    return sa.Column(name, type_, nullable=False, server_default=default)


def upgrade() -> None:
    op.add_column("assignments", column("tests_version", sa.Integer, "1"))
    op.create_table(
        "trial_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("language", sa.String(20), nullable=False),
        sa.Column("files", JSONB, nullable=False),
        column("created_at", Time, sa.func.now()),
    )
    op.create_index("ix_trial_runs_assignment_id", "trial_runs", ["assignment_id"])

    op.drop_index("ix_execution_jobs_queued", "execution_jobs")
    op.alter_column("execution_jobs", "submission_id", nullable=True)
    for new in (
        sa.Column("trial_id", sa.Integer,
                  sa.ForeignKey("trial_runs.id", ondelete="CASCADE"), unique=True),
        sa.Column("token", sa.String(32)),
        sa.Column("lease_until", Time),
        column("available_at", Time, sa.func.now()),
        column("tries", sa.Integer, "0"),
        column("done_tests", sa.Integer, "0"),
        column("total_tests", sa.Integer, "0"),
        sa.Column("verdict", sa.String(30)),
        sa.Column("tests_version", sa.Integer),
        column("compile_output", sa.Text, ""),
        sa.Column("finished_at", Time),
    ):
        op.add_column("execution_jobs", new)
    op.create_check_constraint(
        "one_source", "execution_jobs", "(submission_id IS NULL) <> (trial_id IS NULL)")
    op.create_index(
        "ix_execution_jobs_active", "execution_jobs", ["id"],
        postgresql_where=sa.text("status IN ('queued', 'compiling', 'running')"),
    )

    op.create_table(
        "test_results",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("job_id", sa.Integer,
                  sa.ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("test_case_id", sa.Integer,
                  sa.ForeignKey("test_cases.id", ondelete="SET NULL")),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("is_hidden", sa.Boolean, nullable=False),
        sa.Column("weight", sa.Integer, nullable=False),
        sa.Column("verdict", sa.String(30), nullable=False),
        sa.Column("time_ms", sa.Integer),
        sa.Column("memory_kb", sa.Integer),
        *(sa.Column(name, sa.Text, nullable=False)
          for name in ("input_data", "expected_output", "output", "error_output")),
    )
    op.create_index("ix_test_results_job_id", "test_results", ["job_id"])
    op.create_index("ix_test_results_test_case_id", "test_results", ["test_case_id"])

    op.create_table(
        "grades",
        sa.Column("submission_id", sa.Integer, sa.ForeignKey("submissions.id"),
                  primary_key=True, autoincrement=False),
        sa.Column("auto_score", sa.Numeric(7, 2)),
        sa.Column("override_score", sa.Numeric(7, 2)),
        column("override_reason", sa.Text, ""),
        column("feedback", sa.Text, ""),
        sa.Column("graded_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("graded_at", Time),
    )
    op.execute("INSERT INTO grades (submission_id, auto_score) "
               "SELECT id, score FROM submissions WHERE score IS NOT NULL")
    op.drop_column("submissions", "score")


def downgrade() -> None:
    """คะแนนกลับเป็นจำนวนเต็ม ผลราย test case และการทดลองรันหายไป"""
    op.add_column("submissions", sa.Column("score", sa.Integer))
    op.execute("UPDATE submissions SET score = round(coalesce(override_score, auto_score)) "
               "FROM grades WHERE submission_id = submissions.id")
    op.drop_table("grades")
    op.drop_table("test_results")
    op.execute("DELETE FROM execution_jobs WHERE submission_id IS NULL")
    op.execute("UPDATE execution_jobs SET status = 'queued' "
               "WHERE status IN ('compiling', 'running')")
    op.drop_index("ix_execution_jobs_active", "execution_jobs")
    op.drop_constraint("one_source", "execution_jobs")
    for name in ("finished_at", "compile_output", "tests_version", "verdict", "total_tests",
                 "done_tests", "tries", "available_at", "lease_until", "token", "trial_id"):
        op.drop_column("execution_jobs", name)
    op.alter_column("execution_jobs", "submission_id", nullable=False)
    op.create_index("ix_execution_jobs_queued", "execution_jobs", ["id"],
                    postgresql_where=sa.text("status = 'queued'"))
    op.drop_table("trial_runs")
    op.drop_column("assignments", "tests_version")
