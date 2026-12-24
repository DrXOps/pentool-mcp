"""Test fixtures for pentool-mcp.

Redirect HOME/USERPROFILE to a temporary directory before pentool imports
(config/log paths are created at import time) and reset the process-global
license cache to a clean free state before every test.
"""

from __future__ import annotations

import os
import tempfile

os.environ.setdefault("PENTOOL_LOG_FILE", str(__import__("pathlib").Path(tempfile.gettempdir()) / "pentool-mcp-tests.log"))
os.environ.setdefault("PENTOOL_LOG_LEVEL", "WARNING")

from pathlib import Path  # noqa: E402

TEST_HOME = Path(tempfile.gettempdir()) / "pentool-mcp-test-home"
TEST_HOME.mkdir(parents=True, exist_ok=True)
os.environ["HOME"] = str(TEST_HOME)
os.environ["USERPROFILE"] = str(TEST_HOME)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _pin_clean_session_license():
    import pentool.core.license as lic_mod

    saved = lic_mod._session_license
    lic_mod._session_license = None
    yield
    lic_mod._session_license = saved
