"""Land use sub-model (South Westphalia): carbon sink of forests and land-based measures, from the CLUMondo results
of the published Vensim model `LULC_Submodel_012026.mdl` (Zenodo 10.5281/zenodo.18412629, data
`allScenarios_Cchange_SD_Input.xlsx`, here LULC_SWF_CLUMondo.xlsx; CC BY 4.0).

The sink is reported separately from the energy emissions (as LULUCF in the national inventories), in kt CO2 per
year, positive = removal from the atmosphere:

    sink_baseline     forest sequestration without measures (CLUMondo baseline)
    sink_afforestation, sink_backlanes, sink_mixed_forest
                      difference of each CLUMondo intervention against the baseline, x PI x the lever share
    sink_wind_land    carbon lost on the land of new wind turbines: a one-off loss per new turbine (default 3,543 tC,
                      fitted to the CLUMondo 300-turbine run after removing the avoided grid emissions it contains,
                      3,692 tC per turbine and year, D3.5 p. 13; D3.5 Table 6 states 684 tC), x the new turbines of
                      the energy supply (its wind generation above 2024, 17,620 MWh per turbine); the avoided grid
                      emissions are in the energy supply already. With wind_loss_profile "direct_and_edge" the
                      direct loss of D3.5 Table 6 (684 tC) falls in the construction year and the rest (forest-edge
                      effects) evenly over the 25-year turbine life
    sink_total        sum

    fuelwood_potential_gwh  regional fuelwood that can be harvested per year: forest area by species (CLUMondo 2024 and
                      the 2050 land-use change of each measure, linear from 2025, x PI x the lever share) x the fuel
                      assortment per ha (D3.5 Table 2) / rotation x energy per m3 (LandUseConfig, [A])
    bioenergy_demand_gwh    final demand for biomass and biofuels (households, services, industry) and the fuel of the
                      biomass CHP plants, where the energy results are passed
    fuelwood_coverage share of that demand the regional fuelwood could cover (indicator, no feedback on the sink)

CLUMondo starts in 2024: the baseline holds its 2024 value for 2019-2023; the measures start in 2025 (the first
CLUMondo step of every intervention run differs from the baseline before anything is converted). The measures
add up (the CLUMondo combination runs are not used). Deviations from the Vensim model: issue #3.
"""

from __future__ import annotations

import numpy as np

import interpolation
import pandas as pd

YEARS = np.arange(2019, 2051)
C_TO_CO2 = 44.0 / 12.0
AVOIDED_TC_PER_TURBINE = 3692.0  # tC per turbine and year in the CLUMondo wind series (D3.5 p. 13)
WIND_LOSS_TC_PER_TURBINE = 3543.0  # one-off land carbon loss per new turbine, fitted to the CLUMondo run (issue #3)
MWH_PER_TURBINE = 17620.0  # D3.5 p. 13
COLUMNS = {
    "baseline": "Baseline_Cstock",
    "backlanes": "RefBacklane_Cstock",
    "afforestation_gradual": "AffScenGrad_Cstock",
    "afforestation_fast": "AffScenFast_Cstock",
    "mixed_forest": "MixedForestScen_Cstock",
    "wind300": "WindPower300Scen_Cstock",
}


def read_clumondo(path) -> pd.DataFrame:
    """CLUMondo series in MtC per year by year: baseline sequestration and the difference of each intervention, and
    the turbine count of the 300-turbine run."""
    seq = pd.read_excel(path, sheet_name="sequestration").set_index("timestep")
    diff = pd.read_excel(path, sheet_name="sequestration_diffBaseline").set_index("timestep")
    turb = pd.read_excel(path, sheet_name="WindTurbines").set_index("Year")
    out = pd.DataFrame({k: diff[c] for k, c in COLUMNS.items() if k != "baseline"})
    out["baseline"] = seq[COLUMNS["baseline"]]
    out["turbines300"] = turb[300].reindex(out.index)
    return out.loc[2024:2050]


def fit_wind_loss(path) -> float:
    """One-off land carbon loss per new turbine (tC) in the CLUMondo 300-turbine run: least squares of the wind
    series minus its avoided grid emissions on the new turbines per year, 2025-2039 (the construction years)."""
    d = read_clumondo(path)
    land = (d["wind300"] - d["turbines300"] * AVOIDED_TC_PER_TURBINE / 1e6).loc[2025:2039]
    new = d["turbines300"].diff().loc[2025:2039]
    return float(-(land * new).sum() / (new * new).sum() * 1e6)


# fuel assortment per ha by species (D3.5 Table 2, m3/ha); climate-adapted mixed forest as "other" [A]
FUEL_M3_PER_HA = {"beech": 63.0, "oak": 21.0, "other": 40.0, "spruce": 45.0, "mixed": 40.0}
LUC_SHEETS = {"afforestation": "LUC_aff_grad", "mixed_forest": "LUC_mf"}


def forest_area_ha(path, sheet: str) -> tuple[dict, dict]:
    """Forest area by species (ha) in 2024 and 2050 of a CLUMondo land-use change matrix (km2: rows = 2050 class,
    row "From" = 2024 area), young and mature stands together."""
    m = pd.read_excel(path, sheet_name=sheet).set_index("Unnamed: 0")

    def species(label: str) -> str | None:
        label = str(label).replace(" ", ".").lower()
        if label.startswith("mixed"):
            return "mixed"
        for s in ("beech", "oak", "spruce", "other"):
            if label.endswith("." + s):
                return s
        return None

    start, end = dict.fromkeys(FUEL_M3_PER_HA, 0.0), dict.fromkeys(FUEL_M3_PER_HA, 0.0)
    for col in m.columns:
        s = species(col)
        if s is not None:
            start[s] += float(m.loc["From", col]) * 100
    for row in m.index:
        s = species(row)
        if s is not None:
            end[s] += float(m.loc[row, "To"]) * 100
    return start, end


def _series(points: dict | None, years=YEARS) -> np.ndarray:
    if not points:
        return np.ones(len(years))
    pts = sorted(points.items())
    return interpolation.interp(years, [y for y, _ in pts], [v for _, v in pts])


def _on_years(s: pd.Series, before: float) -> np.ndarray:
    return np.array([float(s.loc[y]) if y in s.index else before for y in YEARS])


@interpolation.follows_city
def run_landuse(city, pi_scenario: float = 1.0, supply_results: dict | None = None,
                demand_results: dict | None = None) -> dict:
    """Land-use sink of `city` (kt CO2 per year, positive = removal); `supply_results` (run_energy_supply) gives
    the wind generation for the turbine count."""
    lu = city.land_use
    d = read_clumondo(lu.xlsx_path)
    out = {"years": YEARS}
    out["sink_baseline"] = _on_years(d["baseline"], float(d["baseline"].iloc[0])) * C_TO_CO2 * 1000
    measures = {
        "sink_afforestation": ("afforestation_" + lu.afforestation, lu.policy_afforestation),
        "sink_backlanes": ("backlanes", lu.policy_backlanes),
        "sink_mixed_forest": ("mixed_forest", lu.policy_mixed_forest),
    }
    for key, (col, policy) in measures.items():
        out[key] = pi_scenario * _series(policy) * _on_years(d[col].loc[2025:], 0.0) * C_TO_CO2 * 1000
    turbines = np.zeros(len(YEARS))
    if supply_results is not None and "power_wind" in supply_results:
        wind = np.asarray(supply_results["power_wind"], dtype=float)  # GWh
        turbines = np.maximum(wind - wind[YEARS.tolist().index(2024)], 0.0) * 1000 / MWH_PER_TURBINE
    out["wind_turbines_new"] = turbines
    new = np.diff(turbines, prepend=turbines[0])
    if getattr(lu, "wind_loss_profile", "one_off") == "direct_and_edge":
        # direct clearing (pad and access road) in the construction year, the rest (forest-edge effects) spread
        # evenly over the turbine life (D3.5 p. 13); the total per turbine is the same
        direct = min(lu.wind_direct_tc_per_turbine, lu.wind_loss_tc_per_turbine)
        kernel = np.full(lu.wind_edge_years, (lu.wind_loss_tc_per_turbine - direct) / lu.wind_edge_years)
        loss = new * direct + np.convolve(new, kernel)[: len(YEARS)]
    else:
        loss = new * lu.wind_loss_tc_per_turbine
    out["sink_wind_land"] = -loss / 1e6 * C_TO_CO2 * 1000
    out["sink_total"] = sum(out[k] for k in ("sink_baseline", *measures, "sink_wind_land"))

    # fuelwood indicator: baseline areas of 2024, the land-use change of each measure ramped in linearly from 2025
    base_area, _ = forest_area_ha(lu.xlsx_path, LUC_SHEETS["afforestation"])
    area = {s: np.full(len(YEARS), a) for s, a in base_area.items()}
    ramp = np.clip((YEARS - 2024) / (2050 - 2024), 0.0, 1.0)
    for key, sheet in LUC_SHEETS.items():
        start, end = forest_area_ha(lu.xlsx_path, sheet)
        share = pi_scenario * _series(getattr(lu, f"policy_{key}"))
        for s in area:
            area[s] = area[s] + (end[s] - start[s]) * ramp * share
    m3 = sum(area[s] * FUEL_M3_PER_HA[s] for s in area) / lu.rotation_years
    out["fuelwood_potential_gwh"] = m3 * lu.fuelwood_mwh_per_m3 / 1000
    if demand_results is not None:
        bio = sum(np.asarray(demand_results.get(k, 0.0), dtype=float)
                  for k in ("hh_heating_biomass", "hh_other_biomass", "service_biofuel", "industry_biofuel"))
        if supply_results is not None:
            chp = np.asarray(supply_results.get("heat_biomass_chp", 0.0)) + np.asarray(
                supply_results.get("power_biomass_chp_el", 0.0))
            bio = bio + chp / lu.biomass_chp_efficiency
        out["bioenergy_demand_gwh"] = bio
        out["fuelwood_coverage"] = np.divide(out["fuelwood_potential_gwh"], bio, out=np.zeros(len(YEARS)),
                                             where=bio > 0)
    return out
