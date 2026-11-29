# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pins where tests/e2e/conftest.py has pytest-playwright keep the trace of each failed e2e test, and how a session names it.

With TRACE_ROOT_OPTION, each session keeps its failed tests' traces in a directory
of its own under that root, names it in its header, and names each failed test's
directory in that test's report. The per-task verify installs no e2e extra, so the
sessions here run the e2e conftest with a stand-in for pytest-playwright's
`--tracing` option and per-test `output_path` fixture, the two it relies on, and
block pytest-playwright itself, which an environment with the e2e extra loads. Each
session records the `output_path` its tests receive, and the stand-in records the
value it returned, so no slug is recomputed here. tests/e2e/test_failure_traces.py
checks the same layout with real Playwright, in the offline lane's e2e job.
"""

import re
from pathlib import Path

import pytest

from tests.e2e._failure_traces import TRACE_ROOT_OPTION

pytest.importorskip("flask")

PLAYWRIGHT_STAND_IN = """
import re

import pytest


def pytest_addoption(parser):
    parser.addoption("--tracing", default="off", choices=["on", "off", "retain-on-failure"])


@pytest.fixture
def output_path(request):
    slug = re.sub(r"[^a-z0-9]+", "-", request.node.nodeid.lower()).strip("-")
    value = str(request.config.rootpath / "test-results" / slug)
    record = request.config.rootpath / "returned-output-paths" / request.node.name
    record.parent.mkdir(exist_ok=True)
    record.write_text(value)
    return value
"""

SCENARIOS = """
import pytest


@pytest.fixture
def received_output_path(output_path, request):
    record = request.config.rootpath / "received-output-paths" / request.node.name
    record.parent.mkdir(exist_ok=True)
    record.write_text(output_path)
    return output_path


@pytest.fixture
def setup_that_fails_after_taking_output_path(received_output_path):
    raise RuntimeError("setup fails on purpose")


def test_fails_on_purpose(received_output_path):
    pytest.fail("fails on purpose")


def test_passes(received_output_path):
    pass


def test_fails_in_setup(setup_that_fails_after_taking_output_path):
    pass
"""

_HEADER = "Playwright traces of failed tests: "

_SECTION_RULE = re.compile(r"-+ Playwright trace -+")

_NO_PYTEST_PLAYWRIGHT = ("-p", "no:playwright")


@pytest.fixture
def e2e_suite_with_playwright_stand_in(
    pytester_laid_out_as_the_e2e_suite: pytest.Pytester, sessions_temp_dir: Path
) -> pytest.Pytester:
    """pytester_laid_out_as_the_e2e_suite, holding the stand-in plugin and e2e/test_scenarios.py, its sessions writing only under tmp_path."""
    pytester_laid_out_as_the_e2e_suite.makepyfile(
        **{"playwright_stand_in": PLAYWRIGHT_STAND_IN, "e2e/test_scenarios": SCENARIOS}
    )
    return pytester_laid_out_as_the_e2e_suite


def _run(pytester: pytest.Pytester, *options: str) -> pytest.RunResult:
    return pytester.runpytest_subprocess(
        *_NO_PYTEST_PLAYWRIGHT, "-p", "playwright_stand_in", "-p", "no:cacheprovider", *options, "e2e"
    )


def _recorded(pytester: pytest.Pytester, record: str, test_name: str) -> Path:
    return Path((pytester.path / record / test_name).read_text())


def _header_directories(result: pytest.RunResult) -> list[Path]:
    return [Path(line.removeprefix(_HEADER)) for line in result.outlines if line.startswith(_HEADER)]


def _trace_sections(result: pytest.RunResult) -> int:
    return sum(1 for line in result.outlines if _SECTION_RULE.fullmatch(line))


def test_a_session_given_a_trace_root_keeps_each_failed_tests_trace_in_its_own_directory_under_that_root_and_names_it(
    e2e_suite_with_playwright_stand_in: pytest.Pytester, tmp_path: Path
) -> None:
    trace_root = tmp_path / "traces"

    result = _run(e2e_suite_with_playwright_stand_in, "--tracing", "retain-on-failure", TRACE_ROOT_OPTION, str(trace_root))

    result.assert_outcomes(failed=1, passed=1, errors=1)
    [session_directory] = _header_directories(result)
    assert session_directory.parent == trace_root
    pytester = e2e_suite_with_playwright_stand_in
    failing_directory = _recorded(pytester, "received-output-paths", "test_fails_on_purpose")
    assert failing_directory == session_directory / _recorded(pytester, "returned-output-paths", "test_fails_on_purpose").name
    result.stdout.fnmatch_lines(
        ["*_ test_fails_on_purpose _*", "*- Playwright trace -*", f"*{failing_directory}*", "*playwright show-trace*"]
    )
    passing_directory = _recorded(pytester, "received-output-paths", "test_passes")
    assert str(passing_directory) not in result.stdout.str()
    assert not trace_root.exists(), "the plumbing writes no directory itself: pytest-playwright makes one only to keep a trace"


def test_a_test_that_fails_in_setup_after_taking_output_path_names_its_trace_directory_on_its_setup_error(
    e2e_suite_with_playwright_stand_in: pytest.Pytester, tmp_path: Path
) -> None:
    result = _run(
        e2e_suite_with_playwright_stand_in, "--tracing", "retain-on-failure", TRACE_ROOT_OPTION, str(tmp_path / "traces")
    )

    setup_directory = _recorded(e2e_suite_with_playwright_stand_in, "received-output-paths", "test_fails_in_setup")
    result.stdout.fnmatch_lines(
        ["*_ ERROR at setup of test_fails_in_setup _*", "*- Playwright trace -*", f"*{setup_directory}*"]
    )
    assert _trace_sections(result) == 2


def test_a_session_given_no_trace_root_leaves_output_path_as_pytest_playwright_gives_it_and_names_no_trace(
    e2e_suite_with_playwright_stand_in: pytest.Pytester,
) -> None:
    result = _run(e2e_suite_with_playwright_stand_in, "--tracing", "retain-on-failure")

    result.assert_outcomes(failed=1, passed=1, errors=1)
    pytester = e2e_suite_with_playwright_stand_in
    for test_name in ("test_fails_on_purpose", "test_passes", "test_fails_in_setup"):
        assert _recorded(pytester, "received-output-paths", test_name) == _recorded(
            pytester, "returned-output-paths", test_name
        )
    assert _header_directories(result) == []
    assert _trace_sections(result) == 0


@pytest.mark.parametrize(
    "plugin_options",
    (
        pytest.param(("-p", "playwright_stand_in", "--tracing", "off"), id="tracing-off"),
        pytest.param((), id="no-pytest-playwright"),
    ),
)
def test_a_trace_root_without_tracing_on_is_a_usage_error_naming_both_options(
    e2e_suite_with_playwright_stand_in: pytest.Pytester, tmp_path: Path, plugin_options: tuple[str, ...]
) -> None:
    result = e2e_suite_with_playwright_stand_in.runpytest_subprocess(
        *_NO_PYTEST_PLAYWRIGHT, *plugin_options, "-p", "no:cacheprovider", TRACE_ROOT_OPTION, str(tmp_path / "traces"), "e2e"
    )

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    usage_error = result.stderr.str()
    assert TRACE_ROOT_OPTION in usage_error and "--tracing" in usage_error
