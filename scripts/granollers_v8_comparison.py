"""
granollers_v8_comparison.py

Paper Task G2: the first Granollers model (v8, granollers_integrated_model.py) against the transferred model
(city_config.GRANOLLERS). Runs the transferred model with the v8 measures added one at a time, then with the v8
calibration and structure, and reports the fossil car km per resident, the car pkm share (driver and passenger) and
the active pkm share at PI = 1 in 2030, 2040 and 2050 for each step. GRANOLLERS itself is not changed. The
configuration carries street greening with factor 1 since 18 December 2026; T0 switches it off so that the steps
keep their order, and the configuration equals T0 plus street greening (row "C").

Steps (cumulative):
  T0  transferred model before street greening (pathway-figure measures, logit transferred from Tallinn and Naples,
        street greening factor 0; the configuration before 18 December 2026)
  T1  + v8 timing: each measure ramps with RP = 0 / 0.5 / 0.75 / 1 (2019 / 2030 / 2040 / 2050) as in v8,
        road pricing 0.10 EUR/km in 2030 x RP
  T2  + car occupancy of v8 (car-passenger attractiveness 0.5 / 1.5 / 1.5 x RP), transferred factor 0.758
  T3  + street greening of v8 (utility +2 active, +1 PT, -2 car, x RP), factor 1
  T4  + all lever factors 1 (the v8 measures at their face value)
  T5  v8 structure: pairwise mode-change flows (class R port of v8, mode_change_damping 0.84, attribute offsets),
        no perceived-time levers, v8 value of time; the port of v8 as it was before the transfer (D32, D35)

Writes data/granollers_v8_comparison/steps.csv and measures.csv.

Usage: python scripts/granollers_v8_comparison.py
"""

from __future__ import annotations

import copy
import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import city_config  # noqa: E402
from run_model import run  # noqa: E402
from update_golden import PKM_METHOD  # noqa: E402

OUT = ROOT / "data" / "granollers_v8_comparison"
YEARS = [2030, 2040, 2050]
V8_REF = {2030: 2587, 2040: 773, 2050: 111}  # fossil car km per resident (v8, REF_MOB)
RP = {2019: 0.0, 2030: 0.5, 2040: 0.75, 2050: 1.0}  # v8 shared ramp


def _ramp(series: dict, neutral: float) -> dict:
    """v8 effective value: neutral + RP(t) x (value - neutral) at the RP years."""
    s = {y: v for y, v in series.items() if y >= 2019}
    out = {2009: neutral}
    for y, r in RP.items():
        v = float(np.interp(y, sorted(s), [s[k] for k in sorted(s)]))
        out[y] = neutral + r * (v - neutral)
    return out


def step_configs() -> list[tuple[str, str, city_config.CityConfig]]:
    configured = city_config.GRANOLLERS
    m0 = copy.deepcopy(configured.mobility)
    m0.lever_calibration = {**m0.lever_calibration, "street_green": 0.0}
    base = dataclasses.replace(configured, mobility=m0)
    steps = [("T0", "transferred model before street greening (factor 0)", base),
             ("C", "transferred model as configured (T0 + street greening, factor 1)", configured)]

    m = copy.deepcopy(m0)
    m.policy_capacity_adaptation = _ramp({2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.85}, 1.0)
    m.policy_parking_cost_adaptation = _ramp({2019: 1, 2030: 1.1, 2040: 1.2, 2050: 1.2}, 1.0)
    m.policy_pt_traveltime_adaptation = _ramp({2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.85}, 1.0)
    m.policy_cycling_attractiveness = _ramp({2019: 0, 2030: 0.5, 2040: 1.5, 2050: 1.5}, 0.0)
    m.policy_road_pricing = _ramp({2019: 0, 2030: 0.10, 2040: 0.30, 2050: 0.30}, 0.0)
    steps.append(("T1", "+ v8 timing (RP ramp) and v8 values of cycling and road pricing in 2030",
                  dataclasses.replace(base, mobility=m)))

    m = copy.deepcopy(m)
    m.policy_car_passenger_attractiveness = _ramp({2019: 0, 2030: 0.5, 2040: 1.5, 2050: 1.5}, 0.0)
    steps.append(("T2", "+ car occupancy of v8 (transferred factor 0.758)", dataclasses.replace(base, mobility=m)))

    m = copy.deepcopy(m)
    m.lever_calibration = {**m.lever_calibration, "street_green": 1.0}
    steps.append(("T3", "+ street greening of v8 (utility +-2, factor 1)", dataclasses.replace(base, mobility=m)))

    m = copy.deepcopy(m)
    m.lever_calibration = dict.fromkeys(m.lever_calibration, 1.0)
    steps.append(("T4", "+ all lever factors 1", dataclasses.replace(base, mobility=m)))

    m = copy.deepcopy(m)
    for k, v in dict(mode_choice="flow", network_capacity=440000.0, push_levers_by_compliance=False,
                     shorter_trips_rechoose_mode=False, initial_split_by_coping_type=False,
                     value_of_time_base=5.09502, road_pricing_od_km=None, cycling_resistance_reduction=None,
                     traffic_calming_time_bonus=None, trip_length_by_mode=None, travel_time_by_mode=None).items():
        setattr(m, k, v)
    steps.append(("T5", "v8 structure: mode-change flows of the class-R port of v8", dataclasses.replace(base, mobility=m)))
    return steps


def measures() -> pd.DataFrame:
    """Measure values at PI = 1 (2030 / 2040 / 2050): v8 effective (series x RP) against the configuration."""
    g = city_config.GRANOLLERS.mobility
    cal = g.lever_calibration

    def at(series: dict) -> str:
        if not series:
            return "none"
        ks = sorted(series)
        return " / ".join(f"{float(np.interp(y, ks, [series[k] for k in ks])):g}" for y in YEARS)

    v8 = {
        "capacity (factor)": ({2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.85}, 1.0, g.policy_capacity_adaptation),
        "parking cost (factor)": ({2019: 1, 2030: 1.1, 2040: 1.2, 2050: 1.2}, 1.0, g.policy_parking_cost_adaptation),
        "road pricing (EUR/km)": ({2019: 0, 2030: 0.10, 2040: 0.30, 2050: 0.30}, 0.0, g.policy_road_pricing),
        "cycling attractiveness": ({2019: 0, 2030: 0.5, 2040: 1.5, 2050: 1.5}, 0.0, g.policy_cycling_attractiveness),
        "PT travel time (factor)": ({2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.85}, 1.0, g.policy_pt_traveltime_adaptation),
        "car-passenger attractiveness": ({2019: 0, 2030: 0.5, 2040: 1.5, 2050: 1.5}, 0.0, g.policy_car_passenger_attractiveness),
        "street greening (utility units)": ({2019: 1, 2050: 1}, 0.0, g.policy_street_green),
        "area toll": ({}, 0.0, g.policy_area_toll),
    }
    keys = {"capacity (factor)": "capacity", "parking cost (factor)": "parking", "road pricing (EUR/km)": "road_pricing",
            "cycling attractiveness": "cycling", "PT travel time (factor)": "pt_traveltime",
            "car-passenger attractiveness": "car_passenger", "street greening (utility units)": "street_green"}
    rows = []
    for name, (series, neutral, cfg) in v8.items():
        rows.append({"measure": name, "v8 series": at(series), "v8 effective (x RP)": at(_ramp(series, neutral)) if series else "none",
                     "configured series": at(cfg), "transferred factor": cal.get(keys.get(name, ""), "")})
    rows.append({"measure": "EV share (%)", "v8 series": "20 / 55 / 80", "v8 effective (x RP)": "20 / 55 / 80",
                 "configured series": at(g.ev_pi_trajectory), "transferred factor": ""})
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, label, cfg in step_configs():
        mob = run(cfg, 1.0, PKM_METHOD)["mobility"]
        for y in YEARS:
            rows.append({"step": key, "description": label, "year": y,
                         "car_fossil_km_cap": float(mob.loc[y, "centroid.dist_car_fossil_km_cap_yr"]),
                         "v8_car_fossil_km_cap": V8_REF[y],
                         "car_pkm_share_pct": 100 * float(mob.loc[y, "centroid.modal_split.car"]
                                                          + mob.loc[y, "centroid.modal_split.car passenger"]),
                         "active_pkm_share_pct": 100 * float(mob.loc[y, "centroid.modal_split.bicycle"]
                                                             + mob.loc[y, "centroid.modal_split.walk"])})
    st = pd.DataFrame(rows)
    me = measures()
    st.round(3).to_csv(OUT / "steps.csv", index=False)
    me.to_csv(OUT / "measures.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_columns", 20, "display.max_colwidth", 60):
        print(me.to_string(index=False), "\n")
        print(st.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
