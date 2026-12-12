"""
lever_identifiability.py

Identifiability of the lever calibration factors that lie on a bound of the joint mobility fit (issue #8).

The joint fit (regsim `sd_knowing.recalibrate_joint`, branch `claude/amazing-albattani-91kpjq`, commit `44c471d`,
`src/regsim/causal/sd_knowing.py`) bounds every lever factor to `factor_bounds = (0.01, 100.0)`; logit scale and
adjustment are fitted with them. Its objective is the sum of squared errors (shares) of the ABM light pathway
shares (reference at PI = 0, all measures at PI = 1) and of the single-measure effects on the car-driver pkm share.

For each factor on a bound this script

- profiles that objective over the factor from 1e-3 to 1e4 with all other parameters at their configured values
  (one-at-a-time profile: pathway and effect terms, `profile`),
- refits the factor alone within these wider bounds (bounded scalar minimisation in log space, `refit`),
- runs the model with the factor at the other end of the fit range (0.01 <-> 100) and reports the change of the
  2050 car-driver pkm share and emissions at PI = 1 (`sensitivity`).

Used by `scripts/make_calibration_report.py` (section "Identifiability" of `docs/calibration.md`).

    python scripts/lever_identifiability.py
"""

from __future__ import annotations

import copy
import dataclasses
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibration_targets as ct  # noqa: E402

FIT_BOUNDS = (0.01, 100.0)  # regsim sd_knowing.recalibrate_joint(factor_bounds=...)
WIDE_BOUNDS = (1e-3, 1e4)
GRID = np.logspace(-3, 4, 29)  # four points per decade
FLAT_REL = 0.01  # a factor range whose objective lies within 1 % of the profile minimum counts as flat
AFFECTED = [("naples", "cycling"), ("south_westphalia", "parking"), ("south_westphalia", "cycling"),
            ("south_westphalia", "car_passenger")]
# Factors that ended on a bound of the joint fit and are now configured with a refit value off the bound (South
# Westphalia cycling refitted alone; Naples cycling from the refit with the adjustment rate at most 0.5); they stay
# profiled.
REFITTED = {("south_westphalia", "cycling"), ("naples", "cycling")}
CITY_NAME = {"tallinn": "Tallinn", "naples": "Naples", "south_westphalia": "South Westphalia"}


def with_factor(city: str, lever: str, factor: float, lever_pi: dict | None = None):
    c = ct.get_city(city)
    m = copy.copy(c.mobility)
    m.lever_calibration = {**m.lever_calibration, lever: float(factor)}
    if lever_pi is not None:
        m.lever_pi = lever_pi
    return dataclasses.replace(c, mobility=m)


def _split(cfg, pi: float) -> pd.DataFrame:
    ms = ct.run_mobility(cfg, pi)["centroid"]["modal_split"]
    return pd.DataFrame(ms, index=range(2019, 2051))


@lru_cache(maxsize=None)
def _targets(city: str):
    """ABM light pathway shares per (year, scenario, group) and single-measure effects per (year, measure)."""
    d = ct.abm(city)
    path, eff = {}, {}
    for (year, measure), g in d.groupby(["year", "measure"]):
        s = ct._shares(g)
        if measure in ct.SCENARIOS:
            for group, modes in ct.GROUPS.items():
                path[(year, measure, group)] = float(sum(s.get(x, 0.0) for x in modes))
        elif measure in ct.MEASURE_LEVER:
            ref = ct._shares(d[(d["year"] == year) & (d["measure"] == "reference")])
            eff[(year, measure)] = float(s.get("car", 0.0) - ref.get("car", 0.0))
    return path, eff


def objective(city: str, lever: str, factor: float) -> dict:
    """Pathway and effect terms of the joint-fit objective (sums of squared share errors) and their RMSE (pp)."""
    path, eff = _targets(city)
    cfg = with_factor(city, lever, factor)
    splits = {"reference": _split(cfg, 0.0), "all_measures": _split(cfg, 1.0)}
    ep = [splits[sc].loc[y, list(ct.GROUPS[g])].sum() - t for (y, sc, g), t in path.items()]
    off = dict.fromkeys(ct.LEVERS, 0.0)
    none = _split(with_factor(city, lever, factor, off), 1.0)
    ee = []
    for (y, measure), t in eff.items():
        one = _split(with_factor(city, lever, factor, {**off, ct.MEASURE_LEVER[measure]: 1.0}), 1.0)
        ee.append(one.loc[y, "car"] - none.loc[y, "car"] - t)
    ep, ee = np.array(ep), np.array(ee)
    return {"factor": factor, "sse_pathway": float(ep @ ep), "sse_effects": float(ee @ ee),
            "sse_total": float(ep @ ep + ee @ ee), "pathway_rmse_pp": 100 * float(np.sqrt(np.mean(ep ** 2))),
            "effect_rmse_pp": 100 * float(np.sqrt(np.mean(ee ** 2)))}


@lru_cache(maxsize=None)
def profile(city: str, lever: str) -> pd.DataFrame:
    return pd.DataFrame([objective(city, lever, f) for f in GRID])


@lru_cache(maxsize=None)
def refit(city: str, lever: str) -> dict:
    """Best factor within WIDE_BOUNDS: the grid minimum, refined between its neighbouring grid points (the profile
    has plateaus where the lever saturates, so a minimiser over the whole range can stop on one)."""
    p = profile(city, lever)
    i = int(p["sse_total"].idxmin())
    lo, hi = GRID[max(i - 1, 0)], GRID[min(i + 1, len(GRID) - 1)]
    r = minimize_scalar(lambda x: objective(city, lever, float(np.exp(x)))["sse_total"],
                        bounds=(np.log(lo), np.log(hi)), method="bounded", options={"xatol": 1e-3})
    best = objective(city, lever, float(np.exp(r.x)))
    return best if best["sse_total"] <= p.loc[i, "sse_total"] else p.loc[i].to_dict()


def flat_range(p: pd.DataFrame) -> tuple[float, float]:
    """Factor range of the grid whose objective lies within FLAT_REL of the profile minimum."""
    ok = p[p["sse_total"] <= p["sse_total"].min() * (1 + FLAT_REL)]
    return float(ok["factor"].min()), float(ok["factor"].max())


def indicators_2050(cfg) -> dict:
    f = ct.run(cfg, 1.0, ct.PKM_METHOD)
    return {"car_driver_pct": 100 * f["mobility"].loc[2050, f"{ct.PKM_METHOD}.modal_split.car"],
            "emissions_kt": float(f["energy_supply"].loc[2050, "total_emissions_kt"])}


def sensitivity(city: str, lever: str) -> dict:
    now = ct.get_city(city).mobility.lever_calibration[lever]
    other = FIT_BOUNDS[0] if now >= FIT_BOUNDS[1] else FIT_BOUNDS[1]
    a, b = indicators_2050(ct.get_city(city)), indicators_2050(with_factor(city, lever, other))
    return {"configured": now, "other_end": other, "car_driver_pct": a["car_driver_pct"],
            "d_car_driver_pp": b["car_driver_pct"] - a["car_driver_pct"], "emissions_kt": a["emissions_kt"],
            "d_emissions_kt": b["emissions_kt"] - a["emissions_kt"]}


def _num(x: float) -> str:
    return f"{x:.0f}" if x >= 1000 else f"{x:.3g}"


def reading(now: float, best: dict, change_pct: float, flat: tuple[float, float]) -> str:
    """Plain-text reading of one profile."""
    lo, hi = flat
    if lo <= now <= hi and (lo <= GRID[0] or hi >= GRID[-1]):
        side = f"below {_num(hi)}" if lo <= GRID[0] else f"above {_num(lo)}"
        return f"not identifiable {side}: every value there fits within {100 * FLAT_REL:g} %"
    if change_pct > -100 * FLAT_REL:
        return f"identified: optimum {best['factor']:.3g}, objective {change_pct:+.2f} %"
    return (f"better fit at {best['factor']:.3g} (objective {change_pct:+.2f} %); the configured value lies outside "
            f"the {100 * FLAT_REL:g} % range {_num(lo)} to {_num(hi)}")


def summary() -> pd.DataFrame:
    rows = []
    for city, lever in AFFECTED:
        p = profile(city, lever)
        now = ct.get_city(city).mobility.lever_calibration[lever]
        cur = objective(city, lever, now)
        best = refit(city, lever)
        lo, hi = flat_range(p)
        s = sensitivity(city, lever)
        change = 100 * (best["sse_total"] / cur["sse_total"] - 1)
        rows.append({
            "city": CITY_NAME[city], "lever": lever, "factor": now, "objective": cur["sse_total"],
            "refit factor": best["factor"], "objective change (%)": change,
            "range within 1 %": f"{_num(lo)} to {_num(hi)}", "reading": reading(now, best, change, (lo, hi)),
            "other end": s["other_end"], "car-driver share 2050 (pp)": s["d_car_driver_pp"],
            "emissions 2050 (kt)": s["d_emissions_kt"],
        })
    return pd.DataFrame(rows)


def main() -> int:
    pd.set_option("display.width", 200)
    print(summary().to_string(index=False))
    for city, lever in AFFECTED:
        print(f"\n{city} {lever}")
        print(profile(city, lever).round(5).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
