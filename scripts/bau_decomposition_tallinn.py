"""
bau_decomposition_tallinn.py

Change of the Tallinn car share (driver and passenger, passenger-km, centroid lengths as the calibration) in the
reference (PI = 0) from 2019 to 2050, by driver (paper Task E2, docs/handover_paper.md). Each driver is switched off
alone (held at its 2019 value); "all drivers off" holds all of them. Internal and origin-destination traffic are
reported separately, against the ABM light reference runs (abm_base_year/abm_light_tallinn.csv), whose demand inputs
differ from the base year by the population only (abm_light_population.csv: demand_input_<year>_population).

Writes data/bau_decomposition_tallinn/decomposition.csv and abm_reference.csv.
Run (repository root): python scripts/bau_decomposition_tallinn.py
"""

from __future__ import annotations

import copy
import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from city_config import TALLINN, YEARS  # noqa: E402
from mobility import MODE_IDX, TRAFFIC_TYPES, TRIP_LENGTHS, TT_IDX, TL_IDX, MobilityModel  # noqa: E402

OUT = ROOT / "data" / "bau_decomposition_tallinn"
CAR = ("car", "car passenger")
REPORT = (2019, 2030, 2040, 2050)


def _const(series: dict) -> dict:
    v = series[min(series)]
    return {2019: v, 2050: v}


def variant(name: str):
    m = copy.deepcopy(TALLINN.mobility)
    off = {
        "population": ("pop_net_increase_internal", "pop_net_increase_od"),
        "CDD": ("cooling_degree_days_trajectory",),
        "car cost per km": ("policy_car_costs_fuel", "policy_car_costs_ev"),
        "EV fleet share": ("ev",),
    }
    names = list(off) if name == "all drivers off" else [name] if name in off else []
    for d in names:
        for attr in off[d]:
            if attr.startswith("pop_net"):
                setattr(m, attr, {2019: 0.0, 2050: 0.0})
            elif attr == "ev":
                v0 = m.ev_pi_trajectory[min(m.ev_pi_trajectory)]
                m.ev_bau_trajectory = {2019: v0, 2050: v0}
            else:
                setattr(m, attr, _const(getattr(m, attr)))
    if name == "instant adjustment":
        m.logit_adjustment = 1.0
    return dataclasses.replace(TALLINN, mobility=m)


def shares(city) -> pd.DataFrame:
    model = MobilityModel(city, pi_scenario=0.0)
    model.run()
    rows = []
    for t, y in enumerate(YEARS):
        if y not in REPORT:
            continue
        pkm = {tt: {mo: 0.0 for mo in MODE_IDX} for tt in TRAFFIC_TYPES}
        for tt in TRAFFIC_TYPES:
            for tl in TRIP_LENGTHS:
                for mo, mi in MODE_IDX.items():
                    trips = model.trips[t, mi, TL_IDX[tl], TT_IDX[tt], :].sum()
                    pkm[tt][mo] += trips * city.mobility.trip_length_by_mode[tt][tl][mi]
        tot = {tt: sum(v.values()) for tt, v in pkm.items()}
        car = {tt: sum(pkm[tt][c] for c in CAR) for tt in TRAFFIC_TYPES}
        rows.append({"year": y, "car_share": sum(car.values()) / sum(tot.values()),
                     "car_share_internal": car["internal"] / tot["internal"],
                     "car_share_od": car["origin destination"] / tot["origin destination"],
                     "internal_pkm_share": tot["internal"] / sum(tot.values()),
                     "population_internal": model.population["internal"][t],
                     "population_od": model.population["origin destination"][t]})
    return pd.DataFrame(rows)


def abm_reference() -> pd.DataFrame:
    d = pd.read_csv(ROOT / "abm_base_year" / "abm_light_tallinn.csv")
    d = d[(d["mode"] != "Total") & d.measure.isin(["baseyear", "reference"])].copy()
    d["pkm"] = d.trips * d.avg_travel_distance_km
    d["year"] = d.year.replace({"base": "2019"}).astype(int)
    d["car"] = d["mode"].isin(["Car", "CarP"])
    rows = []
    for y, g in d.groupby("year"):
        internal = g.aggregation.str.startswith("Internal")
        tot, car = g.pkm.sum(), g.pkm[g.car].sum()
        rows.append({"year": y, "car_share": car / tot,
                     "car_share_internal": g.pkm[g.car & internal].sum() / g.pkm[internal].sum(),
                     "car_share_od": g.pkm[g.car & ~internal].sum() / g.pkm[~internal].sum(),
                     "internal_pkm_share": g.pkm[internal].sum() / tot,
                     "trips_internal": g.trips[internal].sum(), "trips_od": g.trips[~internal].sum()})
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = ["full reference", "population", "CDD", "car cost per km", "EV fleet share", "instant adjustment",
             "all drivers off"]
    frames = []
    for n in names:
        s = shares(variant(n)).assign(variant=n)
        frames.append(s)
    dec = pd.concat(frames, ignore_index=True)
    full = dec[dec.variant == "full reference"].set_index("year")
    dec["change_pp"] = 100 * (dec.car_share - dec.groupby("variant").car_share.transform("first"))
    dec["effect_of_driver_pp"] = dec.apply(
        lambda r: 100 * (full.loc[r.year, "car_share"] - r.car_share) if r.variant != "full reference" else np.nan,
        axis=1)
    dec.round(5).to_csv(OUT / "decomposition.csv", index=False)
    abm = abm_reference()
    abm.round(5).to_csv(OUT / "abm_reference.csv", index=False)
    pd.set_option("display.width", 200)
    print(dec.round(4).to_string(index=False))
    print(abm.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
