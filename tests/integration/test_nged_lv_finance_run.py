# SPDX-License-Identifier: AGPL-3.0-or-later
"""`finance run` on scenarios/bristol-phase1-nged-lv.yaml: the fleet enrolled in NGED's LV Scheduled Utilisation is paid each battery home's capped, clawed-back delivery, and a declaration NGED could not settle is refused before any simulation.

The fleet is answered by a one-minute synthetic simulator: every battery home discharges 2.5 kW from 17:00 to
17:47 and 0.9 kW from 17:48 to 17:59 on each day, and nothing else, so its paid delivery is derived by hand.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any, NoReturn

import numpy as np
import pandas as pd
import yaml

from solar_challenge.fleet import FleetConfig, FleetResults
from solar_challenge.home import SimulationResults
from solar_challenge.timebase import ONE_MINUTE, covered_days
from tests._cli_fleet_simulator import answering, invoke_cli
from tests._finance_builders import make_fleet_results_of, make_sim_results
from tests._markdown_tables import row_cells
from tests._repository_paths import SCENARIOS_DIR

_SCENARIO = SCENARIOS_DIR / "bristol-phase1-nged-lv.yaml"
_WINDOW_HEADING = "### This window's fleet, the same under every assumption"
_A_JANUARY_WORKING_WEEK = ["--start", "2024-01-15", "--end", "2024-01-19"]


def _evening_discharge(start: pd.Timestamp, end: pd.Timestamp) -> SimulationResults:
    """One home's one-minute results over *start* to *end*, its battery discharging 2.5 kW from 17:00 to 17:47 and 0.9 kW from 17:48 to 17:59 each day, and 0 kW otherwise."""
    results = make_sim_results(days=covered_days(start.date(), end.date()), first_day=start.date(), cadence=ONE_MINUTE)
    index = results.battery_discharge.index
    at_five = index.hour == 17
    kw = np.where(at_five & (index.minute < 48), 2.5, np.where(at_five, 0.9, 0.0))
    return dataclasses.replace(results, battery_discharge=pd.Series(kw, index=index))


def _simulate(fleet: FleetConfig, start: pd.Timestamp, end: pd.Timestamp) -> FleetResults:
    return make_fleet_results_of([_evening_discharge(start, end) for _ in fleet.homes], homes=fleet.homes)


def _never_simulated(fleet: FleetConfig, start: pd.Timestamp, end: pd.Timestamp) -> NoReturn:
    raise AssertionError(f"a refused scenario simulated a fleet of {len(fleet.homes)} homes")


def test_finance_run_pays_each_battery_home_its_capped_delivery_less_the_clawback() -> None:
    result = invoke_cli(["finance", "run", str(_SCENARIO), *_A_JANUARY_WORKING_WEEK], answering(_simulate))

    assert result.exit_code == 0, result.output
    assert (
        "Model: **capacity at events, central band, capacity delivery baseline, dispatched participation, "
        "1.0 kW declared per battery home under a 5% grace and a penalisation multiplier of 3**"
    ) in result.output.splitlines(), result.output
    # Per home and day: 48 min paid at the 1.0 kW cap and 12 min at 0.9 kW × (0.95 − 3 × 0.05) = 0.72 kW, so
    # 0.8 + 0.144 = 0.944 kWh; 18:00 pays 0. 100 homes over the 2 h event: 47.2 kW.
    assert row_cells(result.output, _WINDOW_HEADING, "Per-event paid delivery") == ["47.2 kW"]
    # 47.2 kW × 2 h × £0.214/kWh × 87 events, net of the 25% aggregator share: £1,318.15.
    assert row_cells(result.output, _WINDOW_HEADING, "Annual fleet income") == ["£1,318"]


def _committed_with(tmp_path: Path, key: str, value: str) -> Path:
    """The committed scenario with its grid_services_model's *key* set to *value*, written under *tmp_path*."""
    document: dict[str, Any] = yaml.safe_load(_SCENARIO.read_text(encoding="utf-8"))
    document["finance"]["grid_services_model"][key] = value
    path = tmp_path / f"nged-lv-{key}-{value}.yaml"
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    return path


def _assert_refused_before_any_simulation(path: Path, *named: str) -> None:
    result = invoke_cli(["finance", "run", str(path), *_A_JANUARY_WORKING_WEEK], answering(_never_simulated))

    assert result.exit_code == 1, result.output
    output = " ".join(result.output.split())
    assert all(part in output for part in ("Configuration error:", "declared_kw_per_home", *named)), output


def test_finance_run_refuses_the_declaration_on_an_observed_fleet(tmp_path: Path) -> None:
    _assert_refused_before_any_simulation(_committed_with(tmp_path, "participation", "observed"), "participation=observed")


def test_finance_run_refuses_the_declaration_on_the_operational_baseline(tmp_path: Path) -> None:
    _assert_refused_before_any_simulation(
        _committed_with(tmp_path, "delivery_baseline", "operational"), "delivery_baseline=operational"
    )
