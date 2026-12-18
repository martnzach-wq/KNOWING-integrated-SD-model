"""
new_resident_split.py

Paper Task G1: mode split of the trips of new residents (Vensim TR DemandIncreasePop). "base_year" (Vensim, the
configured default) splits them as the base-year trips; "current" splits them as the trips of the previous year. Both
keep the base-year trips per person. For each region, BAU (PI = 0) and the pathway (PI = 1): car-driver pkm share
2030 / 2040 / 2050, pathway and single-measure RMSE against ABM light, total emissions 2050, and the error of the
reference (BAU) car share (driver + passenger) against ABM light.

Writes data/new_resident_split/{summary,shares,bau_error}.csv.

Usage: python scripts/new_resident_split.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import calibration_targets as ct  # noqa: E402
from run_model import get_city  # noqa: E402

OUT = ROOT / "data" / "new_resident_split"
CITIES = ["tallinn", "naples", "south_westphalia", "granollers"]
SPLITS = ["base_year", "current"]
YEARS = [2030, 2040, 2050]


def _set_split(split: str) -> None:
    for c in CITIES:
        get_city(c).mobility.new_resident_split = split
    for f in (ct.model, ct.single_lever_split, ct.abm):
        f.cache_clear()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary, shares, bau = [], [], []
    try:
        for split in SPLITS:
            _set_split(split)
            for c in CITIES:
                row = {"split": split, "city": c}
                for pi, label in ((0.0, "BAU"), (1.0, "PI = 1")):
                    res = ct.model(c, pi)
                    mob, es = res["mobility"], res["energy_supply"]
                    for y in YEARS:
                        shares.append({"split": split, "city": c, "scenario": label, "year": y,
                                       "car_driver_pkm_share_pct": 100 * mob.loc[y, "centroid.modal_split.car"]})
                    row[f"emissions_2050_{label}_kt"] = float(es.loc[2050, "total_emissions_kt"])
                if c in ct.ABM_FILES:
                    pw = ct.pathway_table(c)
                    row["pathway_rmse_pp"] = ct.metrics(pw.error_pp)["RMSE (pp)"]
                    row["pathway_max_abs_pp"] = float(pw.error_pp.abs().max())
                    row["effect_rmse_pp"] = ct.metrics(ct.effect_table(c).error_pp)["RMSE (pp)"]
                    ref = pw[(pw.scenario == "reference") & (pw.group == "car (driver + passenger)")]
                    for r in ref.itertuples():
                        bau.append({"split": split, "city": c, "year": r.year, "abm_pct": 100 * r.target,
                                    "model_pct": 100 * r.model, "error_pp": r.error_pp})
                summary.append(row)
    finally:
        _set_split("base_year")
    s = pd.DataFrame(summary)
    sh = pd.DataFrame(shares).pivot_table(index=["city", "scenario", "year"], columns="split",
                                          values="car_driver_pkm_share_pct").reset_index()
    sh["change_pp"] = sh["current"] - sh["base_year"]
    b = pd.DataFrame(bau)
    s.round(4).to_csv(OUT / "summary.csv", index=False)
    sh.round(4).to_csv(OUT / "shares.csv", index=False)
    b.round(4).to_csv(OUT / "bau_error.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(s.round(3).to_string(index=False), "\n")
        print(sh.round(3).to_string(index=False), "\n")
        print(b.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
