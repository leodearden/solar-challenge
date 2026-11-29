# SPDX-License-Identifier: AGPL-3.0-or-later
"""The per-test budget of a serial run of e2e tests as the offline lane's e2e job runs them, at idle priority on a loaded host.

It is the slowest pace a lane pass has been measured at, with headroom
(docs/orchestrator-config.md §8). tests/unit/test_e2e_lane.py bounds the e2e
suite step's `timeout` by it, and tests/e2e/test_failure_traces.py the pytest
session it starts in the lane, so a slower lane that raises the budget raises both.
"""

SERIAL_BUDGET_SECS_PER_TEST = 30
