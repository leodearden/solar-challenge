# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where an e2e session keeps the Playwright trace of each failed test, and how its report names it.

A session given TRACE_ROOT_OPTION keeps them in session_trace_directory, one
directory per test, as pytest-playwright's `--tracing retain-on-failure` writes
them; trace_section is the report section naming a failed test's directory.
tests/e2e/conftest.py applies them, tests/unit/test_e2e_failure_traces.py pins
that plumbing, and tests/e2e/test_failure_traces.py checks it with real Playwright.
"""

from datetime import datetime
from pathlib import Path

TRACE_ROOT_OPTION = "--failure-trace-root"

_SHOW_TRACE = "uv run --locked --extra dev --extra web --extra e2e playwright show-trace"


def session_trace_directory(root: Path, started_at: datetime, pid: int) -> Path:
    """Return the directory under *root* of the session that started at *started_at*, in UTC, in process *pid*."""
    return root / f"{started_at:%Y%m%dT%H%M%SZ}-{pid}"


def trace_section(test_directory: Path) -> tuple[str, str]:
    """Return the report section, its title and text, naming *test_directory* as where this attempt's trace is kept."""
    return (
        "Playwright trace",
        f"{test_directory} holds this attempt's trace: trace.zip, or trace-<n>.zip per browser context. Open it with\n"
        f"{_SHOW_TRACE} {test_directory / 'trace.zip'}",
    )
