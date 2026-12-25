from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import alembic
from sqlalchemy import inspect, text

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base

OLD_DATA = """
INSERT INTO users (email, password_hash, full_name, role, created_at) VALUES
  ('a@x.co', 'hash-a', 'A', 'admin', '2026-12-04 08:00:00'),
  ('t@x.co', 'hash-t', 'T', 'teacher', '2026-12-04 09:00:00'),
  ('s@x.co', 'hash-s', 'S', 'student', '2026-12-04 10:00:00');
INSERT INTO courses (code, name, teacher_id) VALUES ('C1', 'One', 2), ('C2', 'Two', 2);
INSERT INTO enrollments (course_id, user_id) VALUES (1, 3);
INSERT INTO problems (course_id, title, description, allowed_languages, time_limit_ms,
  memory_limit_mb, deadline) VALUES (1, 'P', 'd', 'python,cpp', 1000, 256, '2027-01-01 12:00:00');
INSERT INTO test_cases (problem_id, input_data, expected_output, is_hidden)
  VALUES (1, 'in', 'out', true);
INSERT INTO submissions (problem_id, user_id, language, code, status, score, submitted_at)
  VALUES (1, 3, 'python', 'print(1)', 'pending', 0, '2026-12-05 01:02:03');
"""


def test_upgrade_keeps_old_data(scratch_engine):
    with scratch_engine.begin() as connection:
        connection.execute(text("SET LOCAL timezone = 'Asia/Bangkok'"))  # ต้องไม่มีผลต่อเวลาเดิม
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        alembic(connection, command.upgrade, "head")

        users = connection.execute(text(
            "SELECT email, password_hash, roles.name, is_active, created_at FROM users "
            "JOIN user_roles ON user_id = users.id JOIN roles ON roles.id = role_id "
            "ORDER BY users.id"
        )).all()
        assert [tuple(u[:4]) for u in users] == [
            ("a@x.co", "hash-a", "admin", True),
            ("t@x.co", "hash-t", "teacher", True),
            ("s@x.co", "hash-s", "student", True),
        ]
        assert users[0].created_at == datetime(2026, 12, 4, 8, tzinfo=UTC)
        schedule = connection.execute(text(
            "SELECT section_id, due_at, late_until, opens_at <= now() AS opened, status "
            "FROM assignment_schedules JOIN assignments ON id = assignment_id")).one()
        assert tuple(schedule) == (
            1, datetime(2027, 1, 1, 12, tzinfo=UTC), None, True, "published")
        sent = connection.execute(text(
            "SELECT section_id, attempt, s.status, j.tries, path, storage_name, size, j.status "
            "FROM submissions s JOIN submission_files f ON f.submission_id = s.id "
            "JOIN execution_jobs j ON j.submission_id = s.id")).one()
        assert tuple(sent[:5]) == (1, 1, "queued", 0, "main.py")
        assert (settings.storage_dir / sent.storage_name).read_bytes() == b"print(1)"
        assert sent.size == 8 and sent[7] == "queued"
        assert connection.scalar(text("SELECT submitted_at FROM submissions")) == datetime(
            2026, 12, 5, 1, 2, 3, tzinfo=UTC)
        assert connection.execute(text(
            "SELECT assignment_id, expected_output FROM test_cases")).one() == (1, "out")
        codes = connection.scalars(text("SELECT join_code FROM sections")).all()
        assert len(set(codes)) == 2 and all(len(code) == 10 for code in codes)
        new_id = connection.scalar(text(
            "INSERT INTO assignments (course_id, title, description, allowed_languages, "
            "time_limit_ms, memory_limit_mb) VALUES (1, 'n', 'd', 'c', 1, 1) RETURNING id"))
        assert new_id == 2

        sections = connection.execute(text(
            "SELECT course_id, teacher_id, name, term, is_closed FROM sections ORDER BY id")).all()
        assert [tuple(s) for s in sections] == [
            (1, 2, "กลุ่มเดิม", "ไม่ระบุ", False), (2, 2, "กลุ่มเดิม", "ไม่ระบุ", False)]
        assert connection.execute(text(
            "SELECT section_id, user_id FROM enrollments")).all() == [(1, 3)]

        alembic(connection, command.downgrade, "0001")
        assert connection.execute(text(
            "SELECT course_id, user_id FROM enrollments")).all() == [(1, 3)]
        assert tuple(connection.execute(text(
            "SELECT code, status, score FROM submissions")).one()) == ("print(1)", "pending", 0)
        assert connection.scalar(text("SELECT deadline FROM problems")) == datetime(
            2027, 1, 1, 12)
        assert connection.scalars(text("SELECT role FROM users ORDER BY id")).all() == [
            "admin", "teacher", "student"]
        assert connection.scalar(text("SELECT created_at FROM users WHERE id = 1")) == datetime(
            2026, 12, 4, 8)


def test_join_codes_survive_the_move_to_sections_and_back(scratch_engine):
    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        alembic(connection, command.upgrade, "0002")
        query = "SELECT id, join_code FROM courses ORDER BY id"
        before = connection.execute(text(query)).all()
        alembic(connection, command.upgrade, "head")
        assert connection.execute(text(
            "SELECT course_id, join_code FROM sections ORDER BY id")).all() == before
        connection.execute(text("UPDATE sections SET join_code = NULL WHERE course_id = 2"))
        alembic(connection, command.downgrade, "0002")
        after = connection.execute(text(query)).all()
        assert after[0] == before[0] and len(after[1].join_code) == 10


def test_scores_move_to_grades_and_back(scratch_engine):
    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        alembic(connection, command.upgrade, "0004")
        connection.execute(text("UPDATE submissions SET status = 'accepted', score = 70"))
        alembic(connection, command.upgrade, "head")
        assert connection.execute(text(
            "SELECT submission_id, auto_score, override_score FROM grades")).all() == [
                (1, 70, None)]
        assert connection.scalar(text("SELECT count(*) FROM execution_jobs")) == 1
        connection.execute(text("UPDATE grades SET override_score = 88.5, override_reason = 'x'"))
        connection.execute(text(
            "INSERT INTO trial_runs (assignment_id, user_id, language, files) "
            "VALUES (1, 2, 'python', '[]'); "
            "INSERT INTO execution_jobs (trial_id) VALUES (1)"))
        alembic(connection, command.downgrade, "0004")
        assert connection.execute(text("SELECT status, score FROM submissions")).all() == [
            ("accepted", 89)]
        assert connection.scalar(text("SELECT count(*) FROM execution_jobs")) == 1


def test_code_analysis_leaves_judged_work_alone(scratch_engine):
    tables = ("submissions", "submission_files", "execution_jobs", "test_results", "grades")

    def rows(connection):
        return [connection.execute(text(f"SELECT t::text FROM {name} t ORDER BY 1")).all()
                for name in tables]

    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        alembic(connection, command.upgrade, "0005")
        connection.execute(text(
            "UPDATE execution_jobs SET status = 'done', verdict = 'accepted', tests_version = 1; "
            "UPDATE submissions SET status = 'accepted'; "
            "INSERT INTO grades (submission_id, auto_score) VALUES (1, 70)"))
        before = rows(connection)
        alembic(connection, command.upgrade, "0006")
        assert rows(connection) == before
        assert connection.scalar(text("SELECT count(*) FROM code_analysis")) == 0
        connection.execute(text("INSERT INTO code_analysis (submission_id) VALUES (1)"))
        alembic(connection, command.downgrade, "0005")
        assert rows(connection) == before


@pytest.mark.parametrize(("before_it", "revision"), [("0006", "0007"), ("0007", "0008")])
def test_new_tables_leave_everything_alone(scratch_engine, before_it, revision):
    def rows(connection):
        return {name: connection.execute(text(f"SELECT t::text FROM {name} t ORDER BY 1")).all()
                for name in old}

    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        alembic(connection, command.upgrade, before_it)
        connection.execute(text("INSERT INTO grades (submission_id, auto_score) VALUES (1, 70)"))
        old = [name for name in inspect(connection).get_table_names()
               if name != "alembic_version"]
        before = rows(connection)
        assert before["submissions"] and before["users"]
        alembic(connection, command.upgrade, revision)
        assert rows(connection) == before
        alembic(connection, command.downgrade, before_it)
        assert rows(connection) == before


def test_structure_columns_do_not_change_old_results(scratch_engine):
    results = "SELECT id, average, maximum, review, note FROM similarity_results"
    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        alembic(connection, command.upgrade, "0008")
        connection.execute(text(
            "INSERT INTO submissions (assignment_id, user_id, language, attempt) "
            "SELECT assignment_id, user_id, language, 99 FROM submissions LIMIT 1; "
            "INSERT INTO similarity_runs (id, assignment_id, language) "
            "SELECT 1, assignment_id, 'python' FROM submissions LIMIT 1; "
            "INSERT INTO similarity_results (run_id, first_id, second_id, average, maximum, note) "
            "SELECT 1, min(id), max(id), 40, 60, 'x' FROM submissions"))
        before = connection.execute(text(results)).all()
        assert before
        alembic(connection, command.upgrade, "0009")
        assert connection.execute(text(results)).all() == before
        assert connection.execute(text(
            "SELECT structure, structure_partial FROM similarity_results")).all() == [(None, False)]
        alembic(connection, command.downgrade, "0008")
        assert connection.execute(text(results)).all() == before


def test_unknown_role_stops_the_migration(scratch_engine):
    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "0001")
        connection.execute(text(OLD_DATA))
        connection.execute(text("UPDATE users SET role = 'owner' WHERE id = 3"))
    with pytest.raises(RuntimeError), scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "head")
    with scratch_engine.connect() as connection:
        assert "problems" in inspect(connection).get_table_names()
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0001"


def test_empty_database_matches_the_models(scratch_engine):
    with scratch_engine.begin() as connection:
        alembic(connection, command.upgrade, "head")
        context = MigrationContext.configure(connection, opts={"compare_server_default": True})
        assert compare_metadata(context, Base.metadata) == []
        leftovers = connection.scalars(text(
            "SELECT relname FROM pg_class WHERE relname LIKE '%problem%' "
            "UNION SELECT conname FROM pg_constraint WHERE conname LIKE '%problem%'")).all()
        assert leftovers == []
