"""
paper_per_capita.py

Data of the revised Table 4 and of the Tallinn backcast figure (paper Task E3, docs/handover_paper.md):

- paper/population_by_region.csv: population per year 2019-2050 of Tallinn, Naples, South Westphalia and Granollers,
  BAU (PI = 0) and pathway (PI = 1): the population of the energy balance (MAED-City CETS, the basis of the D3.3 CO2
  per inhabitant indicator of Tallinn: 901 kt / 436,772 = 2.06 t in 2019) and the mobility zones (internal, OD);
- paper/table4_per_capita.csv: t CO2 per inhabitant in 2019, 2030 and 2050, the change 2019-2050, cumulative t CO2 per
  inhabitant 2019-2050 (sum of the annual values per inhabitant) and final energy in MWh per inhabitant in 2050, for
  the total emissions (with imported electricity) and the emissions within the city (without);
- paper/backcast_tallinn_series.csv and paper/backcast_tallinn_multiples.csv (with --dashboards <path of
  knowing-city-dashboards>, which needs regsim): CO2 per inhabitant within the city against 2019 for the pathway of
  the Tallinn dashboard (all lever multiples 1) and the backcast solution closest to it
  (cities/tallinn/results/backcast_deviation.json), with the four D3.3 targets; the lever multiples of that solution.
  The per-capita quantity is the one the backcast was solved on (dashboard: mobility population of the internal zone);
  the series on the energy-balance population is given as well.

Run (repository root): python scripts/paper_per_capita.py [--dashboards <path>]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import mobility  # noqa: E402
from run_model import get_city, run  # noqa: E402

OUT = ROOT / "paper"
CITIES = ("tallinn", "naples", "south_westphalia", "granollers")
SCENARIOS = {"BAU": 0.0, "pathway": 1.0}
D33_2019 = 2.06  # t CO2 per inhabitant within the city, Tallinn 2019 (D3.3)


def commit(path: Path) -> str:
    return subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def model_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    pops, rows = [], []
    for city in CITIES:
        for scen, pi in SCENARIOS.items():
            f = run(city, pi, "centroid")
            ed, es = f["energy_demand"], f["energy_supply"]
            pop = ed["population"].astype(float)
            p = pd.DataFrame({"region": city, "scenario": scen, "year": ed.index,
                              "population_energy_balance": pop.to_numpy()})
            mm = mobility.MobilityModel(get_city(city), pi_scenario=pi)
            p["population_mobility_internal"] = np.asarray(mm.population["internal"], dtype=float)
            p["population_mobility_od"] = np.asarray(mm.population["origin destination"], dtype=float)
            pops.append(p)
            for name, kt in (("total (with imported electricity)", es["total_emissions_kt"]),
                             ("within the city (without imported electricity)",
                              es["total_emissions_kt"] - es["em_elec_imp"])):
                t = kt.astype(float) * 1000 / pop  # t CO2 per inhabitant
                rows.append({"region": city, "scenario": scen, "emissions": name,
                             "t_per_inhabitant_2019": t.loc[2019], "t_per_inhabitant_2030": t.loc[2030],
                             "t_per_inhabitant_2050": t.loc[2050], "change_2019_2050_t": t.loc[2050] - t.loc[2019],
                             "change_2019_2050_pct": 100 * (t.loc[2050] / t.loc[2019] - 1),
                             "cumulative_2019_2050_t": t.loc[2019:2050].sum(),
                             "final_energy_2050_MWh_per_inhabitant": ed["total_final_energy"].loc[2050] * 1000
                             / pop.loc[2050]})
    return pd.concat(pops, ignore_index=True), pd.DataFrame(rows)


def backcast(dashboards: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    sys.path.insert(0, str(dashboards))
    os.environ.setdefault("KNOWING_SD_MODEL", str(ROOT))
    from knowing_dash.adapter import SDAdapter

    a = SDAdapter(dashboards / "cities/tallinn/dashboard.yaml", str(ROOT), workers=1)
    sol = json.loads((dashboards / "cities/tallinn/results/backcast_deviation.json").read_text())
    runs = {"pathway": a.run(a.defaults(), sol.get("options", {})),
            "backcast (deviation)": a.run(sol["multipliers"], sol.get("options", {}))}
    q = "emissions_territorial_per_capita"
    targets = {m["year"]: m["target"] for m in sol["margins"] if m["quantity"] == q}
    maed = run("tallinn", 1.0, "centroid")["energy_demand"]["population"].astype(float)
    rows = []
    for name, r in runs.items():
        for y in range(2019, 2051):
            v = r.loc[y]
            rows.append({"series": name, "year": y, "change_vs_2019": v[q] / r.loc[2019, q] - 1,
                         "t_per_inhabitant_mobility_population": v[q] * 1000,
                         "population_mobility": v["population"],
                         "t_per_inhabitant_energy_balance": v["emissions_territorial"] * 1000 / maed.loc[y],
                         "population_energy_balance": maed.loc[y]})
    for y, t in sorted(targets.items()):
        rows.append({"series": "D3.3 target", "year": y, "change_vs_2019": t,
                     "t_per_inhabitant_energy_balance": D33_2019 * (1 + t)})
    series = pd.DataFrame(rows)
    mult = []
    for k, m in sol["multipliers"].items():
        lab = next(lv.label for lv in a.levers if lv.key == k)
        mult.append({"lever": k, "label": lab.get("en", k), "multiple": m,
                     "kind": "timing (tempo)" if k.endswith("_tempo") else "intensity",
                     "level": a.level_text(k, m, "en")})
    a.close()
    return series, pd.DataFrame(mult)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dashboards", type=Path, help="path of knowing-city-dashboards (backcast exports)")
    args = p.parse_args()
    note = f"SD model commit {commit(ROOT)}"
    pops, table = model_tables()
    pops.round(1).to_csv(OUT / "population_by_region.csv", index=False)
    table.round(4).to_csv(OUT / "table4_per_capita.csv", index=False)
    pd.set_option("display.width", 220)
    print(note)
    print(table.round(3).to_string(index=False))
    if args.dashboards:
        series, mult = backcast(args.dashboards)
        series.round(5).to_csv(OUT / "backcast_tallinn_series.csv", index=False)
        mult.round(4).to_csv(OUT / "backcast_tallinn_multiples.csv", index=False)
        print("dashboards commit", commit(args.dashboards))
        print(series[series.year.isin([2019, 2030, 2035, 2040, 2050])].round(4).to_string(index=False))
        print(mult.to_string(index=False))


if __name__ == "__main__":
    main()
