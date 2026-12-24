import subprocess
import sys

import pytest
from conftest import BACKEND
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize("key", ["", "dev-only-change-me", "a" * 64, "short-but-random-8Kq2"])
def test_weak_secret_key_is_refused_without_printing_it(key):
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, secret_key=key)
    if key:
        assert key not in str(error.value)


def test_missing_secret_key_is_refused(monkeypatch):
    monkeypatch.delenv("SECRET_KEY")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_app_does_not_start_with_a_weak_key(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "dev-only-change-me")
    done = subprocess.run(
        [sys.executable, "-c", "import app.main"], cwd=BACKEND, capture_output=True, text=True
    )
    assert done.returncode != 0
    assert "SECRET_KEY must be" in done.stderr
