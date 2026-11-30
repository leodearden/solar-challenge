# Battery Sizing with Grid-Services Events: the Victron Sweep, Enrolled and Not

**Task:** #1707; re-priced by #1810; re-baselined by #1811
**Code:** [`scripts/measure_battery_sizing.py`](../scripts/measure_battery_sizing.py) (`measure`, `first_homes`, `print_report`); [`src/solar_challenge/optimize.py`](../src/solar_challenge/optimize.py) (`enumerate_configs`, `run_sweep`, `rank`, `ReferenceComparison`)
**Tests:** [`tests/integration/test_battery_sizing_end_to_end.py`](../tests/integration/test_battery_sizing_end_to_end.py)
**Measurement:** [`scripts/measure_battery_sizing.py`](../scripts/measure_battery_sizing.py) (§2, §4), smoke-tested offline by [`tests/unit/test_measurement_scripts.py`](../tests/unit/test_measurement_scripts.py)

---

## 1. The Question

Does a larger battery earn back its extra capital cost once grid-services event income is
counted? PRD [`docs/prds/event-dispatch-and-battery-sizing.md`](prds/event-dispatch-and-battery-sizing.md)
§1 item 5 asks for the answer to be recorded here: the install sweep over the four Victron
configurations of its §2.3 on the board fleet, enrolled in the events and not, at the low,
central and high bands. §4 holds what the sweep returned.

## 2. How It Was Measured

From the worktree root of task 1811's branch (`task/1811`), started on 2026-11-29, timed by
`/usr/bin/time -v`:

    uv run --locked --extra dev python scripts/measure_battery_sizing.py --homes 20 --workers 10

The script printed the commit it ran on, `ff66c14201aa533b48bd79c0b404fd17dac10fb8`, with
no uncommitted change. That is `task/1811`'s commit "docs(§8.1): the operational baseline is
P376 BL01, with one departure at the simulation boundary"; a rebase onto main rewrites the
SHA, so the subject names it. The commit that records this run here changes no code. Task
1707 first ran the sweep, on 2026-11-27, and task 1810 re-priced it at the high band it set,
on 2026-11-29. This run re-meters its dispatched rows on the operational baseline's P376 BL01
days (§3); its observed rows are task 1810's, figure for figure.

- **Population.** The first 20 of `scenarios/bristol-phase1-victron.yaml`'s 100 homes.
  `first_homes` scales the grant, `finance.grant_gbp`, to 20/100 of the scenario's £250,000.
  The grant is the one project total in `FinanceConfig`: every other cost is per home, per
  kWh or kW, or a fraction. So each per-home figure of the 20-home run stands for the
  100-home fleet at the same mix. This is this run's reading of PRD §2.2's "first 20 homes,
  scaled to 100", whose table was in fleet totals; the columns here are per home. Every home
  gets the same PV and battery, so the homes differ only in their load.
- **Period.** The scenario's own: 2024-01-01 to 2024-12-31, 366 days.
- **Weather.** PVGIS's TMY at Bristol (51.45, −2.58), scaled to PVGIS's 2005–2020 mean
  annual GHI ([`docs/tmy-irradiation-scaling.md`](tmy-irradiation-scaling.md)), read from
  the weather cache committed under `tests/fixtures/weather_cache`, the script's default
  `--cache-dir`. The run needs no network: the script refuses a cache that holds no TMY at
  the scenario's location, so it never fetches one, nor puts one into the committed cache.
- **Workers and cost.** A process pool of 10 workers on a shared 32-core host, whose load
  average stood at about 70 when the run began and about 280 when it ended. It took 1 h
  41 min of wall clock, 60 fleet simulations of 20 homes over the year, each 62 to 149 s
  (task 1810's run also made 60). The largest process, the script's own, peaked at 10.4 GB
  resident (`/usr/bin/time`'s maximum resident set size, 10,406,788 kB): it holds one
  projection's simulated fleets at a time.
- **Install.** Every home has 4 kWp of PV on a 3.68 kW PV inverter (`PV_KWP`,
  `INVERTER_KW`). 4 kWp is the board pool's most common size and 3.68 kW is G98's
  single-phase limit. `optimize.enumerate_configs` installs them, as
  `solar-challenge optimize configs` does.
- **Configurations.** PRD §2.3's four (`BATTERIES`), each battery's nameplate kWh with its
  MultiPlus-II's power: 5.12 kWh at 2.4 kW and 10.24 kWh at 2.4 kW (48/3000), 10.24 kWh at
  3.68 kW and 15.36 kWh at 3.68 kW (48/5000 under G98).
- **Participation.** Dispatched is the scenario as it is set: every battery home enrolled in
  the drawn event windows, discharging at full power through each, within the 3.68 kW site
  export limit. Observed is the same events configuration un-enrolled
  (`participation: observed`): each home runs its own dispatch, and the events are priced
  from the spare capacity it leaves. The two sweeps differ in enrolment alone.

The report opened with what it was measured on:

```
solar_challenge 0.6.0
Commit: ff66c14201aa533b48bd79c0b404fd17dac10fb8
Scenario: /home/leo/src/solar-challenge/.worktrees/1811/scenarios/bristol-phase1-victron.yaml (Bristol Phase 1 Victron), its first 20 of 100 homes, the grant scaled to 20/100 of the scenario's: £50,000
Period: 2024-01-01 to 2024-12-31 (366 days)
Weather: PVGIS TMY at Bristol, UK (51.45, -2.58) from https://re.jrc.ec.europa.eu/api/v5_3/, scaled to its 2005-2020 mean annual GHI, read from the cache in /home/leo/src/solar-challenge/.worktrees/1811/tests/fixtures/weather_cache
Install: every home 4 kWp of PV on a 3.68 kW inverter, with a battery of 5.12 kWh at 2.4 kW; 10.24 kWh at 2.4 kW; 10.24 kWh at 3.68 kW; 15.36 kWh at 3.68 kW
Event window: months [11, 12, 1, 2], weekdays [0, 1, 2, 3, 4], hours [16, 17, 18], 12 events a year of 3 h
Events: delivery baseline operational, site export limit 3.68 kW while a battery exports, event-day seed 0, aggregator share 0.25, utilisation factor 0.6
Participation: dispatched enrols every battery home in the drawn windows; observed is the same events configuration un-enrolled, priced from the spare capacity its own dispatch leaves
```

## 3. How Each Column Is Computed

Each configuration is `optimize.run_sweep`'s own evaluation of that configuration: one
cost-recovery projection over the scenario's 25-year asset life. Each band's table ranks the
four results with `optimize.rank` and compares them with `optimize.ReferenceComparison`, as
`optimize configs` does.

- **Capex/home £** is `ConfigResult.capex_per_home_gbp`: the projection economics' total
  capex divided by the homes.
- **Extra capex/home £** and **Outlay change £/yr** are `ReferenceComparison`'s
  `extra_capex_per_home_gbp` and `outlay_change_gbp`. Each row is compared with the same
  participation's 5.12 kWh / 2.4 kW row at the same band, `optimize.default_reference`'s
  smallest battery at the smallest PV.
- **Solved own-use rate p/kWh** and **Outlay at solved rate £/yr** are the cost-recovery
  solve's. The solve finds the own-use rate at which the project keeps the scenario's
  retained-cash floor of £27 per home per year. The outlay is the representative
  householder's annual outlay at that rate.
- **Events income £/home/yr** is `ConfigResult.grid_services_income_per_home_gbp`: the
  year-1 (the projection's age-0) grid-services income per home, net of the aggregator's
  share, under the operational delivery baseline. Dispatched, it is priced from the
  delivery metered in the enrolled run on each drawn event day: the fleet's mean net import
  over the window's hours on the days NESO's DFS baseline, P376 BL01, chooses, less its mean
  net import over the window on the event day, and 0 when that is negative. For a working
  event day those days are the 10 most recent working days with no event in the 60 days
  before it, all of them when there are 5 to 9, and none, so no delivery, when there are
  fewer; for a non-working one, the middle two by whole-day net import of the 4 most recent
  non-working days with no event. When the 60 days reach before 1 January, the days before
  are completed with the nearest after
  ([`docs/cost-recovery-finance-model.md`](cost-recovery-finance-model.md) §8.1). Observed,
  it is priced from the firm spare capacity the homes' own dispatch leaves on each eligible
  day the window covers.
- **Pays for itself** is `ReferenceComparison.pays_for_itself`: the configuration is
  feasible and its outlay is not above the reference's. This is the cost-recovery ranking's
  verdict (PRD §6 decision 4), not a payback or NPV test.
- **Rank** orders the feasible rows by outlay at the solved rate, as `optimize.rank` does. A
  row the solve cannot fund within the 23 p/kWh retail baseline would print `infeasible`;
  none did.
- **Bands.** A band changes only the rates the events are priced at
  (`gridservices.GRID_SERVICES_RATE_BANDS`). Each configuration was simulated once per
  participation, and its three bands were priced from those simulations.

## 4. What the Sweep Returned

The tables below are the script's standard output, pasted as printed.

### 4.1 Low Band

| Participation | Rank | Battery kWh | Battery kW | Capex/home £ | Extra capex/home £ | Solved own-use rate p/kWh | Outlay at solved rate £/yr | Outlay change £/yr | Events income £/home/yr | Pays for itself |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| dispatched | 1 | 10.24 | 2.4 | £7,564 | +£1,280 | 9.71 | £643.54 | -£40.05 | £4.83 | yes |
| dispatched | 2 | 10.24 | 3.68 | £7,564 | +£1,280 | 9.72 | £646.10 | -£37.50 | £4.92 | yes |
| dispatched | 3 | 15.36 | 3.68 | £8,844 | +£2,560 | 11.13 | £663.96 | -£19.63 | £10.99 | yes |
| dispatched | 4 | 5.12 | 2.4 | £6,284 | +£0 | 8.23 | £683.59 | +£0.00 | £1.02 | yes |
| observed | 1 | 10.24 | 3.68 | £7,564 | +£1,280 | 9.57 | £631.99 | -£47.38 | £6.37 | yes |
| observed | 2 | 10.24 | 2.4 | £7,564 | +£1,280 | 9.57 | £632.13 | -£47.24 | £5.63 | yes |
| observed | 3 | 15.36 | 3.68 | £8,844 | +£2,560 | 10.79 | £648.09 | -£31.27 | £12.13 | yes |
| observed | 4 | 5.12 | 2.4 | £6,284 | +£0 | 8.23 | £679.37 | +£0.00 | £1.19 | yes |

### 4.2 Central Band

| Participation | Rank | Battery kWh | Battery kW | Capex/home £ | Extra capex/home £ | Solved own-use rate p/kWh | Outlay at solved rate £/yr | Outlay change £/yr | Events income £/home/yr | Pays for itself |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| dispatched | 1 | 10.24 | 2.4 | £7,564 | +£1,280 | 9.58 | £641.44 | -£41.53 | £9.66 | yes |
| dispatched | 2 | 10.24 | 3.68 | £7,564 | +£1,280 | 9.60 | £649.99 | -£32.98 | £9.83 | yes |
| dispatched | 3 | 15.36 | 3.68 | £8,844 | +£2,560 | 10.78 | £658.08 | -£24.89 | £21.97 | yes |
| dispatched | 4 | 5.12 | 2.4 | £6,284 | +£0 | 8.20 | £682.97 | +£0.00 | £2.04 | yes |
| observed | 1 | 10.24 | 3.68 | £7,564 | +£1,280 | 9.39 | £628.95 | -£50.06 | £12.74 | yes |
| observed | 2 | 10.24 | 2.4 | £7,564 | +£1,280 | 9.41 | £635.24 | -£43.77 | £11.27 | yes |
| observed | 3 | 15.36 | 3.68 | £8,844 | +£2,560 | 10.36 | £645.80 | -£33.22 | £24.26 | yes |
| observed | 4 | 5.12 | 2.4 | £6,284 | +£0 | 8.21 | £679.01 | +£0.00 | £2.37 | yes |

### 4.3 High Band

| Participation | Rank | Battery kWh | Battery kW | Capex/home £ | Extra capex/home £ | Solved own-use rate p/kWh | Outlay at solved rate £/yr | Outlay change £/yr | Events income £/home/yr | Pays for itself |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| dispatched | 1 | 15.36 | 3.68 | £8,844 | +£2,560 | 7.67 | £606.49 | -£78.58 | £120.86 | yes |
| dispatched | 2 | 10.24 | 2.4 | £7,564 | +£1,280 | 8.47 | £622.29 | -£62.79 | £53.12 | yes |
| dispatched | 3 | 10.24 | 3.68 | £7,564 | +£1,280 | 8.48 | £624.93 | -£60.14 | £54.08 | yes |
| dispatched | 4 | 5.12 | 2.4 | £6,284 | +£0 | 7.89 | £685.07 | +£0.00 | £11.20 | yes |
| observed | 1 | 15.36 | 3.68 | £8,844 | +£2,560 | 6.56 | £573.80 | -£102.00 | £133.43 | yes |
| observed | 2 | 10.24 | 3.68 | £7,564 | +£1,280 | 7.86 | £601.78 | -£74.02 | £70.09 | yes |
| observed | 3 | 10.24 | 2.4 | £7,564 | +£1,280 | 7.92 | £602.87 | -£72.93 | £61.98 | yes |
| observed | 4 | 5.12 | 2.4 | £6,284 | +£0 | 8.03 | £675.80 | +£0.00 | £13.04 | yes |

Read off the tables:

- At every band and in both participations, every configuration is feasible, and every
  larger battery's outlay at the solved rate is below the 5.12 kWh reference's, so each
  pays for itself against it.
- In every row, the dispatched events income is below the observed income for the same
  configuration and band, and the dispatched outlay is above the observed outlay.
- The two 10.24 kWh configurations have the same capex, since the battery inverter is
  unpriced (§5). Their outlays differ by at most £8.55 a year in any band and participation,
  the central band's dispatched pair, where 2.4 kW now ranks first and 3.68 kW second. That
  swap comes from the representative householder, not from BL01 (the last bullet).
- At the high band the 15.36 kWh / 3.68 kW configuration ranks first in both
  participations, where task 1707's rates ranked it third dispatched and second observed.
  Its events income is £120.86 a home a year dispatched and £133.43 observed; the observed
  figure is 2.75 times task 1707's £48.52, as both high-band rates are (5.50 / 2.00,
  330 / 120). Its outlay at the solved rate is £78.58 and £102.00 a year below the
  reference's. In the low and central bands it still ranks third.
- Against task 1810's run, the BL01 baseline moved each dispatched row's events income by at
  most £0.29 a home a year (the 5.12 kWh row at the high band, £10.91 to £11.20), and its
  solved rate by at most 0.01 p/kWh. At those rates, four dispatched rows' outlays moved by
  £5.52 to £7.41 a year: the low band's 15.36 kWh row (£669.48 to £663.96 at 11.13 p both
  times), the central band's two 10.24 kWh rows (2.4 kW £647.43 to £641.44 at 9.58 p,
  3.68 kW £643.98 to £649.99 at 9.59 then 9.60 p), and the high band's 5.12 kWh row
  (£677.66 to £685.07 while its rate fell from 7.90 to 7.89 p). The high band's move also
  widens each of its larger rows' outlay change against that reference by about £7.4. The
  other dispatched rows' outlays moved by at most £0.06.
- Those four moves come neither from BL01 nor from the 25-year solve. BL01 changes no
  simulated import or own use, so a home's outlay moves only with the solved rate, in the
  same direction, and a 0.01 p/kWh move shifts it by under £1 on a home's yearly own use.
  The outlay column is the representative householder's: the home whose age-0 outlay is
  closest to the fleet's median (`finance.bill_distribution`). With 20 homes that median is
  the mean of the two middle outlays, which are equally far from it, so float rounding
  picks one of them, and a rate move too small to show at two decimals can switch it. No
  configuration's verdict changed.

## 5. What the Run Leaves Out

- **The bands' sources.** Low and central bracket NESO DFS, high is NGED LV Scheduled
  Utilisation, per Leo's ruling on task 1708 (2026-11-29);
  [`docs/cost-recovery-finance-model.md`](cost-recovery-finance-model.md) §8.1 gives the
  sources.
- **No hold-back.** The base dispatch runs until a window opens, and the battery then
  discharges at full power with whatever charge it holds (PRD §6 decision 3).
- **PV is not curtailed under the export limit.** The site export limit binds only while
  the battery exports.
- **The battery inverter is unpriced.** The scenario leaves
  `finance.battery_inverter_cost_per_kw_gbp` at 0, so the 48/5000's extra cost is not in the
  extra capex.
- **Charge power equals discharge power.** `optimize configs --battery-kw`, and the
  `battery_kw` of each sweep point this script installs, set both, so the 48/3000's 1.8 kW
  charge is not modelled.
- **One round-trip efficiency for both inverters.** Every point keeps the scenario's
  0.911 each way; the 48/5000's 96% is not modelled.
- **One PV size on every home.** The sweep installs 4 kWp everywhere, not the scenario's
  3 to 6 kWp pool.
- **NGED's own product and clawback.** The NGED what-if is
  `scenarios/bristol-phase1-nged-lv.yaml`: the board fleet, `bristol-phase1-flex.yaml`'s
  5 kWh / 2.5 kW homes rather than this sweep's Victron homes, enrolled in NGED LV
  Scheduled Utilisation and priced by `finance run` under NGED's clawback
  ([`docs/cost-recovery-finance-model.md`](cost-recovery-finance-model.md) §8.1).
  `scripts/measure_battery_sizing.py` does not run it: it re-prices each configuration
  under observed participation, which a declared capacity refuses.

## 6. Reproducing

The whole 100-home fleet, from the repository root:

    uv run --locked --extra dev python scripts/measure_battery_sizing.py --workers 10

Scaled from the 20-home run, expect about five times its wall clock, some 9 hours at 10
workers on a host as loaded, and about five times its peak memory, some 50 GB in the
script's own process, since it holds one projection's fleets of every home. It reads
Bristol's TMY from the committed weather cache, and refuses a `--cache-dir` that holds no TMY
at the scenario's location, so it runs offline. `--homes N` keeps the
first N homes with their share of the grant, and `--start`/`--end` shorten the period. A
shortened period must hold a working day with no drawn event to baseline each event day on,
or it is refused; an event day with fewer than five such days in its sixty-day lookback
delivers 0.
