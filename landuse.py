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
                      emissions are in the energy supply already
    sink_total        sum

CLUMondo starts in 2024: the baseline holds its 2024 value for 2019-2023; the measures start in 2025 (the first
CLUMondo step of every intervention run differs from the baseline before anything is converted). The measures
add up (the CLUMondo combination runs are not used). Deviations from the Vensim model: issue #3.
"""

from __future__ import annotations

import numpy as np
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


def _series(points: dict | None, years=YEARS) -> np.ndarray:
    if not points:
        return np.ones(len(years))
    pts = sorted(points.items())
    return np.interp(years, [y for y, _ in pts], [v for _, v in pts])


def _on_years(s: pd.Series, before: float) -> np.ndarray:
    return np.array([float(s.loc[y]) if y in s.index else before for y in YEARS])


def run_landuse(city, pi_scenario: float = 1.0, supply_results: dict | None = None) -> dict:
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
    out["sink_wind_land"] = -new * lu.wind_loss_tc_per_turbine / 1e6 * C_TO_CO2 * 1000
    out["sink_total"] = sum(out[k] for k in ("sink_baseline", *measures, "sink_wind_land"))
    return out
