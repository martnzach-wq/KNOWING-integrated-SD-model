"""
Fit of the Granollers logit mode choice to the v8 checkpoints (candidate for the recalibrated variant of Fig. 8b).

Free parameters: logit scale, logit adjustment and the lever factors; everything else is the Granollers
configuration (GRANOLLERS, unchanged). Targets: km per resident and year of car fossil, public transport and
active modes of the standalone v8 model (granollers_integrated_model.py, REF_MOB) in 2019, 2025, 2030, 2040, 2050
at PI = 1. Objective: sum of squared log ratios (model / target), bounded least squares in log parameters,
started from the transferred configuration and from random starts (seeded).

Two variants:
    free  lever factors 0.01 to 100 (the bounds of the ABM light fits), street greening included
    band  lever factors within 0.27 to 3.5 times the transferred factors (the empirical transfer band of D56)

    python scripts/fit_granollers.py [--starts N] [--seed S]

Writes paper/granollers_recalibration.csv: per variant the fitted parameters, the error at each checkpoint and
the car-driver and car (driver + passenger) pkm shares at PI = 1.
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import calibration_targets as ct  # noqa: E402
from run_model import ROOT, get_city, run  # noqa: E402

COLS = {"car fossil": "dist_car_fossil_km_cap_yr", "public transport": "dist_pt_km_cap_yr",
        "active": "dist_active_km_cap_yr"}
SCALE_BOUNDS = (1e-3, 2.0)  # 1/EUR
LOGIT_ADJ_BOUNDS = (-6.0, 6.0)  # logit of the adjustment share
VARIANTS = {
    "free": dict(levers=["capacity", "parking", "road_pricing", "cycling", "pt_traveltime", "car_passenger",
                         "street_green"], bounds=lambda t: (np.full_like(t, 0.01), np.full_like(t, 100.0))),
    "band": dict(levers=["capacity", "parking", "road_pricing", "cycling", "pt_traveltime", "car_passenger"],
                 bounds=lambda t: (0.27 * t, 3.5 * t)),
}
OUT = ROOT / "paper" / "granollers_recalibration.csv"


def config(x: np.ndarray, levers: list[str], base=None):
    """Granollers configuration with the parameters x (log scale, logit adjustment, log lever factors)."""
    c = copy.deepcopy(base or get_city("granollers"))
    m = c.mobility
    m.logit_scale = float(np.exp(x[0]))
    m.logit_adjustment = float(1 / (1 + np.exp(-x[1])))
    m.lever_calibration = {**m.lever_calibration, **{k: float(np.exp(v)) for k, v in zip(levers, x[2:], strict=True)}}
    return c


def residuals(cfg) -> np.ndarray:
    mob = run(cfg, 1.0)["mobility"]
    return np.array([np.log(mob.loc[y, f"centroid.{COLS[v]}"] / t)
                     for v, refs in ct.GRANOLLERS_REF_MOB.items()
                     for y, t in zip(ct.GRANOLLERS_YEARS, refs, strict=True)])


def fit(variant: str, starts: int = 4, seed: int = 1):
    base = get_city("granollers")
    m = base.mobility
    levers = VARIANTS[variant]["levers"]
    t = np.array([max(m.lever_calibration.get(k, 1.0), 0.01) for k in levers])
    lo, hi = VARIANTS[variant]["bounds"](t)
    lb = np.r_[np.log(SCALE_BOUNDS[0]), LOGIT_ADJ_BOUNDS[0], np.log(lo)]
    ub = np.r_[np.log(SCALE_BOUNDS[1]), LOGIT_ADJ_BOUNDS[1], np.log(hi)]
    x0 = np.clip(np.r_[np.log(m.logit_scale), np.log(m.logit_adjustment / (1 - m.logit_adjustment)), np.log(t)],
                 lb + 1e-9, ub - 1e-9)
    rng = np.random.default_rng(seed)
    best, costs = None, []
    for xs in [x0] + [rng.uniform(lb, ub) for _ in range(starts)]:
        s = least_squares(lambda x: residuals(config(x, levers, base)), xs, bounds=(lb, ub), diff_step=1e-3,
                          max_nfev=400)
        costs.append(s.cost)
        print(f"{variant}: start {len(costs) - 1}, cost {s.cost:.4f}", flush=True)
        if best is None or s.cost < best.cost:
            best = s
    return config(best.x, levers, base), best, costs


def rows(variant: str, cfg, sol, costs) -> list[dict]:
    m = cfg.mobility
    n_best = sum(abs(c - sol.cost) < 1e-3 for c in costs)
    out = [dict(variant=variant, kind="parameter", name="logit_scale", value=m.logit_scale),
           dict(variant=variant, kind="parameter", name="logit_adjustment", value=m.logit_adjustment)]
    out += [dict(variant=variant, kind="lever factor", name=k, value=m.lever_calibration[k])
            for k in VARIANTS[variant]["levers"]]
    out += [dict(variant=variant, kind="fit", name="sum of squared log errors", value=2 * sol.cost),
            dict(variant=variant, kind="fit", name=f"starts reaching the optimum (of {len(costs)})", value=n_best)]
    err = 100 * (np.exp(sol.fun) - 1)
    out += [dict(variant=variant, kind="error_pct", name=f"{v} {y}", value=err[5 * i + j])
            for i, v in enumerate(ct.GRANOLLERS_REF_MOB) for j, y in enumerate(ct.GRANOLLERS_YEARS)]
    mob = run(cfg, 1.0)["mobility"]
    for y in (2019, 2030, 2050):
        car = mob.loc[y, "centroid.modal_split.car"]
        out += [dict(variant=variant, kind="pkm share PI = 1 (%)", name=f"car driver {y}", value=100 * car),
                dict(variant=variant, kind="pkm share PI = 1 (%)", name=f"car driver + passenger {y}",
                     value=100 * (car + mob.loc[y, "centroid.modal_split.car passenger"]))]
    return out


def transfer_rows() -> list[dict]:
    """The transferred configuration (GRANOLLERS) for comparison."""
    g = get_city("granollers")
    r = residuals(g)
    out = [dict(variant="transfer", kind="fit", name="sum of squared log errors", value=float((r ** 2).sum()))]
    err = 100 * (np.exp(r) - 1)
    out += [dict(variant="transfer", kind="error_pct", name=f"{v} {y}", value=err[5 * i + j])
            for i, v in enumerate(ct.GRANOLLERS_REF_MOB) for j, y in enumerate(ct.GRANOLLERS_YEARS)]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--starts", type=int, default=4, help="random starts in addition to the transferred one")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    out = transfer_rows()
    for v in VARIANTS:
        out += rows(v, *fit(v, a.starts, a.seed))
    df = pd.DataFrame(out)
    df.to_csv(OUT, index=False, float_format="%.6g")
    print(f"-> {OUT.relative_to(ROOT)}")
    print(df.pivot_table(index=["kind", "name"], columns="variant", values="value", sort=False).round(3).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
