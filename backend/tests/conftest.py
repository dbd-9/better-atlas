from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Configure an isolated data directory BEFORE importing the app.
_TMP_ROOT = Path(tempfile.mkdtemp(prefix="atlas_pytest_"))
os.environ["ATLAS_DATA_DIR"] = str(_TMP_ROOT / "data")
os.environ["ATLAS_WEB_ENABLED"] = "0"
os.environ["OPENCODE_API_KEY"] = ""
os.environ["ATLAS_MAX_GB"] = "5"
os.environ["ATLAS_ALLOWED_HOSTS"] = "testserver"  # TestClient's default Host header

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    # Existing regression tests exercise the original fully populated study workspace.
    from app.seed import init_db
    init_db(run_library_seed=True)
    with TestClient(app) as c:
        yield c


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)
