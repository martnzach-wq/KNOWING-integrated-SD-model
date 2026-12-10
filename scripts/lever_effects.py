"""
lever_effects.py

Effect of removing one lever, for tests/test_levers.py and docs/levers.md. A lever is removed by setting its
multiple to 0: mobility levers through MobilityConfig.lever_pi, energy-demand groups through
EnergyDemandConfig.policy_energy, supply groups through EnergySupplyConfig.policy_supply, land-use measures through
LandUseConfig.policy_<measure>. The run with the lever
removed is compared with the unchanged run at the same PI.

Usage: python scripts/lever_effects.py   (writes docs/levers.md)
"""

from __future__ import annotations

import copy
import dataclasses
from functools import lru_cache

import numpy as np
import pandas as pd

from run_model import CITIES, ROOT, get_city, run

PKM_METHOD = "centroid"
MOBILITY = ["capacity", "parking", "area_toll", "road_pricing", "cycling", "pt_traveltime", "distance", "car_passenger",
            "ev", "street_green"]
DEMAND = ["households", "services", "industry", "freight", "transport_other"]
SUPPLY = ["pv", "wind", "hydro", "district_heating", "electrolysis", "other"]
LAND_USE = ["afforestation", "backlanes", "mixed_forest"]
LEVERS = ([("mobility", x) for x in MOBILITY] + [("energy demand", x) for x in DEMAND]
          + [("energy supply", x) for x in SUPPLY] + [("land use", x) for x in LAND_USE])

# indicator that removing the lever must raise (+1) or lower (-1) in 2050 at PI = 1
INDICATOR = {"mobility": "car-driver pkm share (pp)", "distance": "final energy (GWh)", "ev": "emissions (kt)",
             "energy demand": "emissions (kt)", "energy supply": "emissions (kt)", "land use": "land sink (kt)"}
# electrolysers add electricity demand, met by grid import; a land-use measure adds to the sink
SIGN = {"electrolysis": -1, **dict.fromkeys(LAND_USE, -1)}
NO_SIGN = {"other"}  # fossil and renewable plants and heat-pump / e-boiler demand in one group
# levers without any effect in a city, with the reason (checked: removing them changes no output)
INACTIVE = {
    ("tallinn", "street_green"): "street greening enters the zone-based attractiveness only (not Tallinn's)",
    ("tallinn", "wind"): "no wind capacity in the IESopt table", ("tallinn", "hydro"): "no hydro capacity",
    ("tallinn", "electrolysis"): "no electrolyser demand in the IESopt table",
    ("granollers", "area_toll"): "no area toll (area_toll_applicable False)",
    ("granollers", "distance"): "no distance-adaptation policy series",
    ("granollers", "ev"): "no BAU EV trajectory: BAU and pathway share one EV curve",
    ("granollers", "street_green"): "lever factor 0 (lever_calibration)",
    **{("granollers", g): "no bau_growth: the group follows the CETS row in every scenario" for g in DEMAND},
    ("granollers", "wind"): "no wind capacity", ("granollers", "hydro"): "no hydro capacity",
    ("granollers", "district_heating"): "no district heating", ("granollers", "electrolysis"): "no electrolyser demand",
    ("naples", "street_green"): "not a Naples lever (empty policy series)", ("naples", "hydro"): "no hydro capacity",
    ("south_westphalia", "area_toll"): "no area toll (area_toll_applicable False)",
    ("south_westphalia", "street_green"): "not a South Westphalia lever (empty policy series)",
    ("south_westphalia", "electrolysis"): "electrolysis follows the hydrogen demand (electrolysis_follows_h2_demand)",
    ("naples", "electrolysis"): "electrolysis follows the hydrogen demand (electrolysis_follows_h2_demand)",
    **{(c, lv): "no land use sub-model" for c in ("tallinn", "granollers", "naples") for lv in LAND_USE},
}


def without(city: str, kind: str, lever: str):
    """CityConfig of ``city`` with ``lever`` removed."""
    c = get_city(city)
    if kind == "mobility":
        m = copy.copy(c.mobility)
        m.lever_pi = {**(m.lever_pi or {}), lever: 0.0}
        return dataclasses.replace(c, mobility=m)
    zero = {2019: 0.0, 2050: 0.0}
    if kind == "energy demand":
        e = copy.copy(c.energy_demand)
        e.policy_energy = {**e.policy_energy, lever: zero}
        return dataclasses.replace(c, energy_demand=e)
    if kind == "land use":
        if c.land_use is None:
            return c
        lu = copy.copy(c.land_use)
        setattr(lu, f"policy_{lever}", zero)
        return dataclasses.replace(c, land_use=lu)
    s = copy.copy(c.energy_supply)
    s.policy_supply = {**s.policy_supply, lever: zero}
    return dataclasses.replace(c, energy_supply=s)


@lru_cache(maxsize=None)
def base(city: str, pi: float):
    return run(city, pi, PKM_METHOD)


@lru_cache(maxsize=None)
def removed(city: str, kind: str, lever: str, pi: float):
    return run(without(city, kind, lever), pi, PKM_METHOD)


def max_abs_diff(a: dict, b: dict) -> float:
    return max(float(np.nanmax(np.abs(a[k].to_numpy() - b[k].to_numpy()))) for k in a)


def indicators(f: dict) -> dict:
    m = f["mobility"].loc[2050]
    return {"car-driver pkm share (pp)": 100 * m[f"{PKM_METHOD}.modal_split.car"], "EV share (%)": m["ev_share_pct"],
            "final energy (GWh)": f["energy_demand"].loc[2050, "total_final_energy"],
            "emissions (kt)": f["energy_supply"].loc[2050, "total_emissions_kt"],
            "cumulative emissions (Mt)": f["energy_supply"]["total_emissions_kt"].sum() / 1000,
            "land sink (kt)": f["land_use"].loc[2050, "sink_total"] if "land_use" in f else float("nan")}


def expectation(city: str, kind: str, lever: str) -> tuple[str | None, int | None]:
    """(indicator, sign) a removal must move at PI = 1; sign None: acts without a fixed direction, 0: inactive."""
    if (city, lever) in INACTIVE:
        return None, 0
    if lever in NO_SIGN and not (city == "granollers"):
        return None, None
    return INDICATOR.get(lever, INDICATOR[kind]), SIGN.get(lever, 1)


def table(pi: float = 1.0) -> pd.DataFrame:
    rows = []
    for city in CITIES:
        b = indicators(base(city, pi))
        for kind, lever in LEVERS:
            r = removed(city, kind, lever, pi)
            d = {k: v - b[k] for k, v in indicators(r).items()}
            ind, sign = expectation(city, kind, lever)
            rows.append(dict(city=city, sub_model=kind, lever=lever, **d,
                             expected="none (inactive)" if sign == 0 else "mixed" if sign is None
                             else f"{ind} {'up' if sign > 0 else 'down'}"))
    return pd.DataFrame(rows)


def granollers_gap() -> pd.DataFrame:
    """Emissions 2050 by part, BAU against PI = 1."""
    a, b = base("granollers", 0.0)["energy_supply"], base("granollers", 1.0)["energy_supply"]
    cols = ["em_transport", "em_other", "em_elec_prod", "em_elec_imp", "em_dh", "total_emissions_kt"]
    return pd.DataFrame({"part": cols, "BAU (kt)": a.loc[2050, cols].to_numpy(), "PI = 1 (kt)": b.loc[2050, cols].to_numpy()}
                        ).assign(**{"difference (kt)": lambda d: d["PI = 1 (kt)"] - d["BAU (kt)"]})


def _md(df: pd.DataFrame, digits: int = 2) -> str:
    out = ["| " + " | ".join(df.columns) + " |",
           "|" + "|".join("---:" if pd.api.types.is_numeric_dtype(df[c]) else "---" for c in df.columns) + "|"]
    for _, r in df.iterrows():
        cells = ["" if isinstance(v, float) and np.isnan(v) else (f"{v:.{digits}f}" if c in ("BAU (kt)", "PI = 1 (kt)") else f"{v:+.{digits}f}")
                 if isinstance(v, float) else str(v) for c, v in r.items()]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def report() -> str:
    t = table(1.0)
    g = granollers_gap()
    gb, gp = base("granollers", 0.0), base("granollers", 1.0)
    ev0, ev1 = (x["mobility"].loc[2050, "ev_share_pct"] for x in (gb, gp))
    car0, car1 = (100 * x["mobility"].loc[2050, f"{PKM_METHOD}.modal_split.car"] for x in (gb, gp))
    em = dict(zip(g["part"], g["difference (kt)"], strict=True))
    tot0, tot1 = g.loc[g.part == "total_emissions_kt", ["BAU (kt)", "PI = 1 (kt)"]].iloc[0]
    sup = {lv: float(t.loc[(t.city == "granollers") & (t.lever == lv), "emissions (kt)"].iloc[0]) for lv in ("pv", "other")}
    return f"""# Lever effects

Generated by `scripts/lever_effects.py`; checked by `tests/test_levers.py`. A lever is removed by setting its
multiple to 0 (`lever_pi`, `policy_energy`, `policy_supply`, `policy_<measure>` of the land use); the table gives the change of the 2050 indicators
against the unchanged run at PI = 1 (positive: higher without the lever). At PI = 0 removing any lever changes no
output (tested for every city and lever).

Expected direction: mobility levers raise the car-driver pkm share when removed, the distance lever the final
energy, the EV lever the emissions; energy-demand and supply groups raise the emissions, except electrolysis
(electrolysers add electricity demand); land-use measures lower the land sink (kt CO2 per year, positive = removal)
when removed. The supply group `other` holds fossil and renewable plants and the
electricity demand of heat pumps and e-boilers together and has no fixed direction (Granollers: the gas CHP only).

{_md(t)}

## Granollers: BAU and PI = 1 differ by {tot0 - tot1:.1f} kt in 2050

Total emissions 2050: BAU {tot0:.1f} kt, PI = 1 {tot1:.1f} kt (the handover's 47.0 and 32.9 kt are the
`mode_specific` pkm method).

{_md(g)}

- **EV fleet.** Granollers has no BAU EV trajectory (`ev_bau_trajectory` empty, `ev_bau_damping_pivot_year`
  None), so BAU and the pathway share one EV curve ({ev0:.0f} % in 2050 in both). In Tallinn, by comparison,
  removing the EV lever alone adds {float(t.loc[(t.city == "tallinn") & (t.lever == "ev"), "emissions (kt)"].iloc[0]):.0f} kt in 2050.
- **Buildings and industry.** No `bau_growth` is set, so every energy-demand group follows the MAED-City CETS row
  in both scenarios: building and industry fuels are identical ({em["em_other"]:+.2f} kt).
- **Local power supply.** The supply levers carry {-em["em_elec_prod"]:.1f} kt (local fossil power); removing the
  `other` group (gas CHP) alone adds {sup["other"]:.1f} kt, the PV group {sup["pv"]:.1f} kt.
- **Mobility.** The mode shift lowers the car-driver pkm share from {car0:.1f} % to {car1:.1f} % and transport
  emissions by {-em["em_transport"]:.1f} kt; street greening is off (lever factor 0) and there is no area toll or
  distance lever.

The BAU of Granollers therefore already contains the electrification and the building pathway of the CETS table;
the PI only moves mode choice and local supply.
"""


def main() -> int:
    out = ROOT / "docs" / "levers.md"
    out.write_text(report(), encoding="utf-8")
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
