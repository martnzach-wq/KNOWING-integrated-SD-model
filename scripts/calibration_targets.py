"""
calibration_targets.py

Calibration targets of the demonstrators and the model values that correspond to them. Used by
tests/test_calibration_targets.py (pass / fail at the stated tolerance) and scripts/make_calibration_report.py
(docs/calibration.md). All model values come from runs with the pkm method of the regression baseline.

Targets
-------
Transport (Tallinn, Naples, South Westphalia): ABM light scenario exports (abm_base_year/abm_light_*.csv).
    pathway shares   passenger-km share per mode (trips x mean distance, internal and OD traffic) of the
                     reference scenario (model: PI = 0) and the all-measures scenario (model: PI = 1),
                     base year, 2030, 2040, 2050
    single measures  change of the car-driver pkm share of one measure against the reference of the same
                     year; model: PI = 1 with only the corresponding lever active (lever_pi) against PI = 1
                     with all levers off
Tallinn, other sub-models: MAED-City direct CO2 2019 (D3.3), district heat (D3.3 Table 6), PALM-4U scenario
    temperatures (Zenodo 10.5281/zenodo.25017130, corrected Tmax 2040), CDD reductions of the PALM-4U measures (D3.3 section 5.5.7.6).
Granollers: checkpoints of the standalone v8 model (granollers_integrated_model.py: REF_MOB, V4_EM).
Superseded targets (kept visible): Tallinn car share 20 % in 2050 (Vensim run, D2.4); Naples car distance
    share 35 % in 2050 (calibrate_naples.py).
"""

from __future__ import annotations

import copy
import dataclasses
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import microclimate as mcm  # noqa: E402
from mobility import run_mobility  # noqa: E402
from run_model import get_city, run  # noqa: E402
from update_golden import PKM_METHOD  # noqa: E402

MODES = {"Car": "car", "CarP": "car passenger", "PT": "public transport", "Bike": "bicycle", "Walk": "walk"}
GROUPS = {"car (driver + passenger)": ("car", "car passenger"), "public transport": ("public transport",),
          "active (bicycle + walk)": ("bicycle", "walk")}
ABM_FILES = {"tallinn": "abm_light_tallinn.csv", "naples": "abm_light_naples.csv", "south_westphalia": "abm_light_swf.csv"}
SCENARIOS = {"reference": 0.0, "all_measures": 1.0}
LEVERS = ["capacity", "parking", "area_toll", "road_pricing", "cycling", "pt_traveltime", "distance", "car_passenger",
          "ev", "street_green"]
MEASURE_LEVER = {"15min_city": "distance", "car_occupancy_bonus": "car_passenger", "cycling_optimization": "cycling",
                 "fleet_transformation": "ev", "parking_management": "parking", "public_transport_optimization": "pt_traveltime",
                 "road_pricing": "road_pricing", "traffic_calming": "capacity", "uvar_pricing": "area_toll"}

# tolerances (stated in docs/calibration.md)
TOL_BASE_YEAR = 1e-3  # share, base-year reproduction
# South Westphalia: the surrounding-zone population is calibrated to the MAED-City transport energy (1.288 x the ABM
# light population), which weights the zones differently from ABM light's own aggregate split
TOL_BASE_YEAR_CITY = {"south_westphalia": 2e-3}
TOL_PATHWAY_PP = {"tallinn": 3.0, "naples": 3.0, "south_westphalia": 5.0}  # max |error| per mode group, pp
TOL_EFFECT_RMSE_PP = 2.0  # RMSE of the single-measure effects, pp of the car-driver pkm share
TALLINN_DIRECT_CO2_2019 = 901.0  # kt, MAED-City (D3.3)
SWF_DIRECT_CO2_2019 = 9340.0  # kt, MAED-City (D3.5)
TOL_DIRECT_CO2 = 0.01  # relative
TOL_BAU_DRIFT_PP = 0.5  # Tallinn BAU 2019-2023, car (driver + passenger) pkm share
PALM_DT = {"tmax": {2030: -0.09, 2040: -0.10, 2050: -0.18}, "tmin": {2030: -0.06, 2040: -0.11, 2050: -0.18}}  # K, city means
TOL_PALM_K = 0.06
TOL_CDD_PP = 0.5  # pp of the CDD reduction
GRANOLLERS_YEARS = [2019, 2025, 2030, 2040, 2050]
GRANOLLERS_REF_MOB = {"car fossil": [4112, 3350, 2587, 773, 111], "public transport": [1330, 855, 766, 1083, 1419],
                      "active": [681, 802, 906, 1185, 1453]}  # km per resident and year, PI = 1 (v8)
GRANOLLERS_V4_EM = [129.4, 83.4, 45.0, 29.1, 13.3]  # kt, electricity only (local fossil power + grid import)
TOL_GRANOLLERS_2019 = 0.03  # relative
TOL_GRANOLLERS_TRAJ = 0.09  # relative, "car and active modes within about 0-9 %" (context handoff of June 2026, docs/development.md)


@lru_cache(maxsize=None)
def model(city: str, pi: float) -> dict[str, pd.DataFrame]:
    return run(city, pi, PKM_METHOD)


def _with_lever_pi(city, lever_pi: dict):
    m = copy.copy(city.mobility)
    m.lever_pi = lever_pi
    return dataclasses.replace(city, mobility=m)


@lru_cache(maxsize=None)
def single_lever_split(city: str, lever: str | None) -> pd.DataFrame:
    """Modal split (pkm, centroid lengths) at PI = 1 with only ``lever`` active (None: all levers off)."""
    lp = dict.fromkeys(LEVERS, 0.0)
    if lever is not None:
        lp[lever] = 1.0
    ms = run_mobility(_with_lever_pi(get_city(city), lp), 1.0)["centroid"]["modal_split"]
    return pd.DataFrame(ms, index=range(2019, 2051))


@lru_cache(maxsize=None)
def abm(city: str) -> pd.DataFrame:
    d = pd.read_csv(ROOT / "abm_base_year" / ABM_FILES[city])
    d = d[d["mode"] != "Total"].copy()
    d["pkm"] = d["trips"] * d["avg_travel_distance_km"]
    d["mode"] = d["mode"].map(MODES)
    d["year"] = d["year"].replace({"base": "2019"}).astype(int)
    return d


def _shares(frame: pd.DataFrame) -> pd.Series:
    s = frame.groupby("mode")["pkm"].sum()
    return s / s.sum()


def pathway_table(city: str) -> pd.DataFrame:
    """Rows: year, scenario, mode group; columns target, model, error_pp."""
    d = abm(city)
    rows = []
    for (year, measure), g in d.groupby(["year", "measure"]):
        if measure not in (*SCENARIOS, "baseyear"):
            continue
        pi = SCENARIOS.get(measure, 0.0)
        target = _shares(g)
        m = model(city, pi)["mobility"].loc[year]
        for group, modes in GROUPS.items():
            t = float(sum(target.get(x, 0.0) for x in modes))
            v = float(sum(m[f"centroid.modal_split.{x}"] for x in modes))
            rows.append(dict(year=year, scenario="base year" if measure == "baseyear" else measure, group=group,
                             target=t, model=v, error_pp=100 * (v - t)))
    return pd.DataFrame(rows)


def effect_table(city: str) -> pd.DataFrame:
    """Single-measure effects on the car-driver pkm share (pp): ABM light against the model."""
    d = abm(city)
    none = single_lever_split(city, None)
    rows = []
    for (year, measure), g in d.groupby(["year", "measure"]):
        if measure not in MEASURE_LEVER:
            continue
        ref = d[(d["year"] == year) & (d["measure"] == "reference")]
        t = _shares(g).get("car", 0.0) - _shares(ref).get("car", 0.0)
        one = single_lever_split(city, MEASURE_LEVER[measure])
        v = one.loc[year, "car"] - none.loc[year, "car"]
        rows.append(dict(year=year, measure=measure, lever=MEASURE_LEVER[measure], target_pp=100 * t, model_pp=100 * v,
                         error_pp=100 * (v - t)))
    return pd.DataFrame(rows)


def metrics(err_pp: pd.Series, target: pd.Series | None = None) -> dict:
    e = np.asarray(err_pp, float)
    out = {"n": len(e), "RMSE (pp)": float(np.sqrt(np.mean(e ** 2))), "MAE (pp)": float(np.mean(np.abs(e))),
           "max |error| (pp)": float(np.max(np.abs(e)))}
    if target is not None:
        t = 100 * np.asarray(target, float)
        out["MAPE (%)"] = float(np.mean(np.abs(e) / np.abs(t)) * 100)
    return out


def tallinn_direct_co2_2019() -> float:
    """Direct CO2 in the city 2019 (kt): transport and building fuels, local fossil power, fossil district heat."""
    es = model("tallinn", 1.0)["energy_supply"]
    return float(es.loc[2019, ["em_transport", "em_other", "em_elec_prod", "em_dh"]].sum())


def swf_waste_table(ef: float | None = None) -> pd.DataFrame:
    """South Westphalia waste CHP: output and emissions without and with the Tallinn fossil factor (PI 0 and 1)."""
    ef = get_city("tallinn").energy_supply.waste_fossil_ef_t_per_gwh if ef is None else ef
    city = get_city("south_westphalia")
    es_cfg = copy.copy(city.energy_supply)
    es_cfg.waste_fossil_ef_t_per_gwh = ef
    counted = dataclasses.replace(city, energy_supply=es_cfg)
    rows = []
    for pi in (0.0, 1.0):
        a = run(city, pi, PKM_METHOD)["energy_supply"]
        b = run(counted, pi, PKM_METHOD)["energy_supply"]
        for y in (2019, 2030, 2040, 2050):
            out = a.loc[y, "heat_waste_chp"] + a.loc[y, "power_waste_chp_el"]
            rows.append({"PI": pi, "year": y, "waste CHP heat + power (GWh)": out,
                         "total emissions (kt)": a.loc[y, "total_emissions_kt"],
                         f"with {ef:g} t/GWh (kt)": b.loc[y, "total_emissions_kt"],
                         "difference (kt)": b.loc[y, "total_emissions_kt"] - a.loc[y, "total_emissions_kt"],
                         "difference (%)": 100 * (b.loc[y, "total_emissions_kt"] / a.loc[y, "total_emissions_kt"] - 1)})
    return pd.DataFrame(rows)


def swf_direct_co2_2019() -> float:
    """Direct combustion CO2 2019 (kt): transport and building fuels, the D3.5 definition."""
    return float(model("south_westphalia", 1.0)["energy_supply"].loc[2019, "emissions_direct_combustion_kt"])


def tallinn_dh_fossil_heat(pi: float = 1.0) -> pd.Series:
    es = model("tallinn", pi)["energy_supply"]
    return es["heat_gas"] + es["heat_oil"]


def tallinn_bau_drift_pp(last: int = 2023) -> float:
    m = model("tallinn", 0.0)["mobility"]
    car = m["centroid.modal_split.car"] + m["centroid.modal_split.car passenger"]
    return float(100 * (car.loc[2019:last] - car.loc[2019]).abs().max())


def tallinn_car_share_2050(pi: float = 1.0) -> float:
    m = model("tallinn", pi)["mobility"].loc[2050]
    return float(m["centroid.modal_split.car"] + m["centroid.modal_split.car passenger"])


def tallinn_palm_table() -> pd.DataFrame:
    """Hot-day temperature change of the pathway against 2019 (feature effect, K): PALM-4U against the model."""
    mc = model("tallinn", 1.0)["microclimate"]
    rows = []
    for o, pts in PALM_DT.items():
        for y, t in pts.items():
            v = float(mc.loc[y, f"{o}_features"] - mc.loc[2019, f"{o}_features"])
            rows.append(dict(output=o, year=y, target_K=t, model_K=v, error_K=v - t))
    return pd.DataFrame(rows)


def tallinn_cdd_table() -> pd.DataFrame:
    """CDD reduction of the full PALM-4U pathway against the 2019 state: D3.3 against the model (beta x dT)."""
    r = mcm.run_microclimate(get_city("tallinn"), 1.0)
    rows = []
    for y, t in mcm.TALLINN_CDD_REDUCTION.items():
        v = float(-r["beta"] * r["dT_mean"][y - 2019])
        rows.append(dict(year=y, target_pct=100 * t, model_pct=100 * v, error_pp=100 * (v - t)))
    return pd.DataFrame(rows)


def granollers_table() -> pd.DataFrame:
    """v8 checkpoints (PI = 1) against the current model: km per resident and electricity-only emissions."""
    m = model("granollers", 1.0)["mobility"]
    es = model("granollers", 1.0)["energy_supply"]
    cols = {"car fossil": "dist_car_fossil_km_cap_yr", "public transport": "dist_pt_km_cap_yr",
            "active": "dist_active_km_cap_yr"}
    rows = []
    for var, refs in GRANOLLERS_REF_MOB.items():
        for y, t in zip(GRANOLLERS_YEARS, refs, strict=True):
            v = float(m.loc[y, f"centroid.{cols[var]}"])
            rows.append(dict(variable=f"{var} (km/cap/yr)", year=y, target=t, model=v, error_pct=100 * (v / t - 1)))
    for y, t in zip(GRANOLLERS_YEARS, GRANOLLERS_V4_EM, strict=True):
        v = float(es.loc[y, ["em_elec_prod", "em_elec_imp"]].sum())
        rows.append(dict(variable="electricity emissions (kt)", year=y, target=t, model=v, error_pct=100 * (v / t - 1)))
    return pd.DataFrame(rows)


def naples_car_share_2050() -> float:
    m = model("naples", 1.0)["mobility"].loc[2050]
    return float(m["centroid.modal_split.car"] + m["centroid.modal_split.car passenger"])
