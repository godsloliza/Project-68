import pytest
from guard import check

DB = "postgresql+psycopg://judge:judge@127.0.0.1:55432/judge_test"
REDIS = "redis://127.0.0.1:56379/0"


def test_scratch_services_are_accepted(tmp_path):
    check("test-secret", DB, REDIS, [tmp_path / "missing"])


@pytest.mark.parametrize(("database", "redis"), [
    (DB.replace("55432", "5432"), REDIS),
    (DB.replace("127.0.0.1", "db.example.com"), REDIS),
    (DB.replace("judge_test", "judge"), REDIS),
    (DB + "?host=other", REDIS),
    (DB, REDIS.replace("56379", "6379")),
])
def test_other_services_are_refused(database, redis):
    with pytest.raises(RuntimeError):
        check("test-secret", database, redis, [])


def test_the_real_secret_is_refused(tmp_path):
    env = tmp_path / ".env"
    env.write_text("SECRET_KEY=the-real-one\n", encoding="utf-8")
    with pytest.raises(RuntimeError) as error:
        check("the-real-one", DB, REDIS, [env])
    assert "the-real-one" not in str(error.value)
