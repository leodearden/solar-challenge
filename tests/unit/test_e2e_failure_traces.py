# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pins where tests/e2e/conftest.py has pytest-playwright keep the trace of each failed e2e test, and how a session names it.

With TRACE_ROOT_OPTION, each session keeps its failed tests' traces in a directory
of its own under that root, names it in its header, and names each failed test's
directory in that test's report. The per-task verify installs no e2e extra, so the
sessions here run the e2e conftest with a stand-in for pytest-playwright's
`--tracing` option and per-test `output_path` fixture, the two it relies on, and
block pytest-playwright itself, which an environment with the e2e extra loads. Each
session records the `output_path` its tests receive, and the stand-in records the
value it returned, so no slug is recomputed here. The pins on a session given a
trace root share one such session. tests/e2e/test_failure_traces.py checks the same
layout with real Playwright, in the offline lane's e2e job.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.e2e._failure_traces import TRACE_ROOT_OPTION, session_directories_named_in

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


@pytest.fixture
def teardown_that_fails_after_taking_output_path(received_output_path):
    yield
    raise RuntimeError("teardown fails on purpose")


def test_fails_on_purpose(received_output_path):
    pytest.fail("fails on purpose")


def test_passes(received_output_path):
    pass


def test_fails_in_setup(setup_that_fails_after_taking_output_path):
    pass


def test_fails_in_teardown(teardown_that_fails_after_taking_output_path):
    pass
"""

_SCENARIO_TESTS = ("test_fails_on_purpose", "test_passes", "test_fails_in_setup", "test_fails_in_teardown")

_TRACING_ON_FAILURE = ("--tracing", "retain-on-failure")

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


def _recorded(session_dir: Path, record: str, test_name: str) -> Path:
    return Path((session_dir / record / test_name).read_text())


def _trace_section_count(result: pytest.RunResult) -> int:
    return sum(1 for line in result.outlines if _SECTION_RULE.fullmatch(line))


@dataclass(frozen=True)
class _TraceRootRun:
    """The session given a trace root: pytest's result, the directory the session ran in, and the trace root it was given."""

    result: pytest.RunResult
    session_dir: Path
    trace_root: Path

    def received_output_path(self, test_name: str) -> Path:
        """Return the output_path the scenario *test_name* received."""
        return _recorded(self.session_dir, "received-output-paths", test_name)


class _TraceRootSession:
    """The scenarios' session with `--tracing retain-on-failure` and a trace root, run in the pytester of whichever test asks first."""

    def __init__(self) -> None:
        self._run: _TraceRootRun | None = None

    def run_in(self, pytester: pytest.Pytester) -> _TraceRootRun:
        """Return the run, running the session in *pytester*'s directory if no test has yet; every later call returns that run."""
        if self._run is None:
            trace_root = pytester.path / "traces"
            result = _run(pytester, *_TRACING_ON_FAILURE, TRACE_ROOT_OPTION, str(trace_root))
            self._run = _TraceRootRun(result, pytester.path, trace_root)
        return self._run


@pytest.fixture(scope="module")
def trace_root_session() -> _TraceRootSession:
    """The one session given a trace root that every test here reads."""
    return _TraceRootSession()


@pytest.fixture
def run_given_a_trace_root(
    trace_root_session: _TraceRootSession, e2e_suite_with_playwright_stand_in: pytest.Pytester
) -> _TraceRootRun:
    """The run of trace_root_session, which this test's e2e suite runs if no earlier test here has."""
    return trace_root_session.run_in(e2e_suite_with_playwright_stand_in)


def test_a_session_given_a_trace_root_keeps_each_failed_tests_trace_in_its_own_directory_under_that_root_and_names_it(
    run_given_a_trace_root: _TraceRootRun,
) -> None:
    run = run_given_a_trace_root
    result = run.result

    result.assert_outcomes(failed=1, passed=2, errors=2)
    [session_directory] = session_directories_named_in(result.outlines)
    assert session_directory.parent == run.trace_root
    failing_directory = run.received_output_path("test_fails_on_purpose")
    returned_directory = _recorded(run.session_dir, "returned-output-paths", "test_fails_on_purpose")
    assert failing_directory == session_directory / returned_directory.name
    result.stdout.fnmatch_lines(
        ["*_ test_fails_on_purpose _*", "*- Playwright trace -*", f"*{failing_directory}*", "*playwright show-trace*"]
    )
    assert str(run.received_output_path("test_passes")) not in result.stdout.str()
    assert not run.trace_root.exists(), (
        "the plumbing writes no directory itself: pytest-playwright makes one only to keep a trace"
    )


def test_a_test_that_fails_in_setup_after_taking_output_path_names_its_trace_directory_on_its_setup_error(
    run_given_a_trace_root: _TraceRootRun,
) -> None:
    run = run_given_a_trace_root

    run.result.stdout.fnmatch_lines(
        [
            "*_ ERROR at setup of test_fails_in_setup _*",
            "*- Playwright trace -*",
            f"*{run.received_output_path('test_fails_in_setup')}*",
        ]
    )


def test_a_test_that_fails_only_at_teardown_names_no_trace_directory_since_pytest_playwright_keeps_none(
    run_given_a_trace_root: _TraceRootRun,
) -> None:
    """Only the call's or a setup's failure has pytest-playwright keep a trace, so a teardown error's report names none."""
    run = run_given_a_trace_root

    run.result.stdout.fnmatch_lines(["*_ ERROR at teardown of test_fails_in_teardown _*"])
    assert str(run.received_output_path("test_fails_in_teardown")) not in run.result.stdout.str()
    assert _trace_section_count(run.result) == 2, "only test_fails_on_purpose's call and test_fails_in_setup's setup name one"


def test_a_session_on_workers_names_in_its_header_the_one_directory_its_workers_keep_their_traces_in(
    e2e_suite_with_playwright_stand_in: pytest.Pytester,
) -> None:
    """Each xdist worker configures itself in a process of its own, yet keeps its traces where the controller's header says."""
    pytester = e2e_suite_with_playwright_stand_in

    result = _run(pytester, "-n", "1", *_TRACING_ON_FAILURE, TRACE_ROOT_OPTION, str(pytester.path / "traces"))

    result.assert_outcomes(failed=1, passed=2, errors=2)
    [session_directory] = session_directories_named_in(result.outlines)
    for test_name in ("test_fails_on_purpose", "test_fails_in_setup"):
        assert _recorded(pytester.path, "received-output-paths", test_name).parent == session_directory


def test_a_session_given_no_trace_root_leaves_output_path_as_pytest_playwright_gives_it_and_names_no_trace(
    e2e_suite_with_playwright_stand_in: pytest.Pytester,
) -> None:
    result = _run(e2e_suite_with_playwright_stand_in, *_TRACING_ON_FAILURE)

    result.assert_outcomes(failed=1, passed=2, errors=2)
    session_dir = e2e_suite_with_playwright_stand_in.path
    for test_name in _SCENARIO_TESTS:
        assert _recorded(session_dir, "received-output-paths", test_name) == _recorded(
            session_dir, "returned-output-paths", test_name
        )
    assert session_directories_named_in(result.outlines) == []
    assert _trace_section_count(result) == 0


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
