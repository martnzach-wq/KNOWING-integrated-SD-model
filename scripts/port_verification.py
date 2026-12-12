"""
port_verification.py

Runs the published Vensim models with PySD (optional dependency: pip install pysd) and compares them with the
Python port. Used by docs/port_verification.md and tests/test_port_verification.py.

PySD-compatible copies. The models are copied to a temporary directory (PySD writes its translated files next to
the model) and changed in four ways that keep their equations:
- data files: the Vensim data sets (.vdfx) are rebuilt as CSV from the files they were imported from, which are in
  this repository (Supply_Data_Tallinn.xlsx, mc4_cal_tallinn.csv, mob_inp10.xlsx);
- GET DATA AT TIME(var, t), which PySD 3.15 does not implement, is replaced by the constant it evaluates to
  (a constant array where var carries a whole subscript range);
- TR ShorterTrips[mode,medium,short,...] and [mode,long,medium,...] use two positions of the dimension
  trip length; they are renamed to TR ShorterTrips MediumToShort and TR ShorterTrips LongToMedium;
- whitespace inside a quoted Excel cell reference (land use) is removed.

Comparisons (identical inputs and parameters on both sides):
- Microclimate: urban features per land-cover class and their contribution to the city-average hot-day
  temperature, with the lambda of the Python fit set in the Vensim model.
- Energy supply: supply, imports and heat by source, Python fed with the core demand of the Vensim data set and
  the Vensim supply configuration (full supply lever, no district-heat fuel accounting).
- Land use (South Westphalia): the carbon sink per measure, all measures on, gradual afforestation, Python fed with
  the Vensim turbine count; the avoided grid emissions in the CLUMondo wind series are set apart.

Usage: python scripts/port_verification.py [--zenodo DIR]
    --zenodo DIR  directory with the Zenodo records (one subdirectory per record id): checks that the repository
                  inputs hold the numbers of the published .vdfx data sets and that the supply tables hold the
                  IESopt yearly balances (record 17608700).
"""

from __future__ import annotations

import argparse
import textwrap
import copy
import csv
import dataclasses
import re
import shutil
import sys
import tempfile
import warnings
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MODELS = ["Submodel_Mobility_v10.mdl", "Submodel_EnergySupply_v4.mdl", "Submodel_MicroClimate_v4.mdl",
          "LULC_Submodel_012026.mdl", "Knowing_Energy_submodel_simplified_fin.mdl"]
ED_MODEL = "Knowing_Energy_submodel_simplified_fin.mdl"
LU_MODEL, LU_XLSX = "LULC_Submodel_012026.mdl", "allScenarios_Cchange_SD_Input.xlsx"  # = LULC_SWF_CLUMondo.xlsx
DOC = ROOT / "docs" / "port_verification.md"
YEARS = np.arange(2019, 2051)
# stage at which PySD fails (checked by tests/test_port_verification.py): models as published / PySD copies
EXPECTED = {
    "Submodel_Mobility_v10.mdl": ("translation", "data files"),
    "Submodel_EnergySupply_v4.mdl": ("initialisation", "-"),
    "Submodel_MicroClimate_v4.mdl": ("initialisation", "-"),
    "LULC_Submodel_012026.mdl": ("initialisation", "-"),
    "Knowing_Energy_submodel_simplified_fin.mdl": ("-", "-"),
}
ZENODO = {"Submodel_Mobility_v10.mdl": "18420490", "Submodel_EnergySupply_v4.mdl": "18421634",
          "Submodel_MicroClimate_v4.mdl": "18420255", "LULC_Submodel_012026.mdl": "18412629",
          "Knowing_Energy_submodel_simplified_fin.mdl": "18421579"}  # records of version 1.0 (the files compared)
CONCEPT = {"Submodel_Mobility_v10.mdl": "18420489", "Submodel_EnergySupply_v4.mdl": "18421633",
           "Submodel_MicroClimate_v4.mdl": "18420254", "LULC_Submodel_012026.mdl": "18412628",
           "Knowing_Energy_submodel_simplified_fin.mdl": "18421578"}  # concept DOIs (all versions)


# --- data files -----------------------------------------------------------------------------------------------
def _norm(s) -> str:
    return " ".join(str(s).split()).lower()


def _text(mdl: Path) -> str:
    """Model text with line continuations joined."""
    return re.sub(r"\\\n[ \t]*", "", mdl.read_text(encoding="latin-1").replace("\r", ""))


def ranges(mdl: Path) -> dict[str, list[str]]:
    """Subscript ranges of a model: normalised name -> elements as spelled in the model."""
    out = {}
    for m in re.finditer(r"^([^\n~=:]+?):\s*\n?([^~]*?)~", _text(mdl).split("\\\\\\---///")[0], re.MULTILINE):
        body = m.group(2)
        if "(" in body or "=" in body or "->" in body or not body.strip():
            continue
        out[_norm(m.group(1))] = [" ".join(e.split()) for e in body.split(",") if e.strip()]
    return out


def _elements(mdl: Path) -> dict[str, str]:
    return {_norm(e): e for els in ranges(mdl).values() for e in els}


def _write(path: Path, times, rows) -> Path:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Time", *times])
        for k, v in rows:
            w.writerow([k, *v])
    return path


def supply_data(out: Path, xlsx: str = "Supply_Data_Tallinn.xlsx") -> Path:
    import openpyxl

    el = _elements(ROOT / "Submodel_EnergySupply_v4.mdl")
    rows, times = [], None
    for r in openpyxl.load_workbook(ROOT / xlsx, data_only=True).active.iter_rows(values_only=True):
        r = [c for c in r if c is not None]
        if not r:
            continue
        if r[0] == "Time":
            times = r[1:]
        elif isinstance(r[1], str):
            rows.append((f"{r[0]}[{el.get(_norm(r[1]), r[1])}]", r[2:]))
        else:
            rows.append((r[0], r[1:]))
    return _write(out / "es_inputs.csv", times, rows)


def microclimate_data(out: Path) -> Path:
    el = _elements(ROOT / "Submodel_MicroClimate_v4.mdl")
    rows, times = [], None
    with open(ROOT / "mc4_cal_tallinn.csv", encoding="latin-1") as fh:
        for r in csv.reader(fh, delimiter=";"):
            if not r or not r[0]:
                continue
            if r[0] == "Time":
                times = [x for x in r[1:] if x]
                continue
            subs = [s for s in r[1:6] if s]
            vals = [float(x.replace(",", ".")) for x in r[6:] if x]
            rows.append((r[0] + ("[" + ",".join(el.get(_norm(s), s) for s in subs) + "]" if subs else ""), vals))
    return _write(out / "mc_inputs.csv", times, rows)


def mobility_data(out: Path) -> Path:
    import openpyxl

    el = _elements(ROOT / "Submodel_Mobility_v10.mdl")
    ws = openpyxl.load_workbook(ROOT / "mob_inp10.xlsx", data_only=True).active
    times = [ws.cell(1, c).value for c in range(8, 13)]  # 2009, 2019, 2030, 2040, 2050
    rows = []
    for r in range(2, 22):  # SimYear ... CopingTypesDistribution (the rows below are notes)
        name, sub = ws.cell(r, 2).value, ws.cell(r, 4).value
        vals = ["" if ws.cell(r, c).value is None else ws.cell(r, c).value for c in range(8, 13)]
        rows.append((name + (f"[{el.get(_norm(sub), sub)}]" if sub else ""), vals))
    return _write(out / "mob_inputs_data.csv", times, rows)


DATA = {"Submodel_EnergySupply_v4.mdl": supply_data, "Submodel_MicroClimate_v4.mdl": microclimate_data,
        "Submodel_Mobility_v10.mdl": mobility_data}


# --- PySD-compatible copies -------------------------------------------------------------------------------------
def _data_value(data_csv: Path, key: str, t: float) -> float:
    with open(data_csv) as fh:
        rows = list(csv.reader(fh))
    times = [float(x) for x in rows[0][1:]]
    for r in rows[1:]:
        if _norm(r[0]) == _norm(key):
            pts = [(a, float(b)) for a, b in zip(times, r[1:], strict=True) if b != ""]
            return float(np.interp(t, [a for a, _ in pts], [b for _, b in pts]))
    raise KeyError(key)


def replace_get_data_at_time(text: str, data_csv: Path, rg: dict) -> str:
    """GET DATA AT TIME(var, t) -> the constant it evaluates to; SUM over a subrange -> the summed constant;
    a whole subscript range -> a new constant array GDAT <var> <t>."""
    new = {}

    def split(var):
        m = re.match(r"\s*([^\[]+?)\s*(\[(.*)\])?\s*$", var)
        return m.group(1), (m.group(3) or "").strip()

    def lit(x):
        return repr(round(x, 12))

    def sum_repl(m):
        name, sub = split(m.group(1))
        return lit(sum(_data_value(data_csv, f"{name}[{e}]", float(m.group(2))) for e in rg[_norm(sub.rstrip("!"))]))

    def repl(m):
        name, sub = split(m.group(1))
        t = float(m.group(2))
        if not sub:
            return lit(_data_value(data_csv, name, t))
        if _norm(sub) in rg:
            v = f"GDAT {name} {int(t)}"
            vals = ",".join(lit(_data_value(data_csv, f"{name}[{e}]", t)) for e in rg[_norm(sub)])
            new[v] = f"{v}[{sub}]=\n\t{vals}\n\t~\t\n\t~\tvalue of the data variable at that time, evaluated for PySD\t|\n"
            return f"{v}[{sub}]"
        return lit(_data_value(data_csv, f"{name}[{sub}]", t))

    text = re.sub(r"SUM\(\s*GET DATA AT TIME\(\s*([^,]+?)\s*,\s*([\d.]+)\s*\)\s*\)", sum_repl, text)
    text = re.sub(r"GET DATA AT TIME\(\s*([^,]+?)\s*,\s*([\d.]+)\s*\)", repl, text)
    if new:
        text = text.replace("{UTF-8}\n", "{UTF-8}\n" + "\n".join(new.values()) + "\n", 1)
    return text


def split_shorter_trips(text: str) -> str:
    return (text.replace("TR ShorterTrips[mode,medium,short,", "TR ShorterTrips MediumToShort[mode,")
                .replace("TR ShorterTrips[mode,long,medium,", "TR ShorterTrips LongToMedium[mode,"))


def strip_cell_whitespace(text: str) -> str:
    """'E3<line break><tab>' -> 'E3': whitespace inside a quoted Excel cell reference (one in the land use model)."""
    return re.sub(r"'([A-Z]+[0-9]+)\s+'", r"'\1'", text)


def prepare(model: str, tmp: Path, pysd_copy: bool) -> tuple[Path, list[str]]:
    """Copy of the model in ``tmp`` (as published, or the PySD-compatible copy) and its data files."""
    src = ROOT / model
    if model == ED_MODEL:  # the published model with the repository table (Tallinn); no change needed
        shutil.copy(ROOT / "EN_MEADCityInput.xlsx", tmp / "EN_MEADCityInput.xlsx")
        shutil.copy(src, tmp / model)
        return tmp / model, []
    if model == LU_MODEL:
        shutil.copy(ROOT / "LULC_SWF_CLUMondo.xlsx", tmp / LU_XLSX)  # GET XLS LOOKUPS, read by PySD directly
        if not pysd_copy:
            shutil.copy(src, tmp / model)
            return tmp / model, []
        path = tmp / f"pysd_{model}"
        path.write_text(strip_cell_whitespace(src.read_text(encoding="latin-1")), encoding="latin-1")
        return path, []
    if model.startswith("Submodel_Mobility"):
        shutil.copy(ROOT / "mob_inputs.csv", tmp / "mob_inputs.csv")  # GET DIRECT CONSTANTS
    if not pysd_copy:
        shutil.copy(src, tmp / model)
        return tmp / model, []
    data = DATA[model](tmp)
    text = replace_get_data_at_time(_text(src), data, ranges(src))
    if model.startswith("Submodel_Mobility"):
        text = split_shorter_trips(text)
    assert "GET DATA AT TIME" not in text
    path = tmp / f"pysd_{model}"
    path.write_text(text, encoding="latin-1")
    return path, [str(data)]


# --- PySD status ------------------------------------------------------------------------------------------------
def _err(e: Exception) -> str:
    return f"{type(e).__name__}: {e}".split("\n")[0].replace("|", "/")[:160]


def check(model: str, pysd_copy: bool = False) -> dict:
    """First stage at which PySD fails ('translation', 'data files', 'initialisation', 'run'), or '-'."""
    import pysd

    with tempfile.TemporaryDirectory() as t, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        path, data = prepare(model, Path(t), pysd_copy)
        try:
            m = pysd.read_vensim(str(path), initialize=False)
        except Exception as e:  # noqa: BLE001 - the error is the result
            return dict(model=model, failed_at="translation", error=_err(e))
        if data:
            try:
                m = pysd.load(m.py_model_file, data_files=data, initialize=False)
            except Exception as e:  # noqa: BLE001
                return dict(model=model, failed_at="data files", error=_err(e))
        try:
            m.initialize()
        except Exception as e:  # noqa: BLE001
            return dict(model=model, failed_at="initialisation", error=_err(e))
        try:
            m.run()
        except Exception as e:  # noqa: BLE001
            return dict(model=model, failed_at="run", error=_err(e))
    return dict(model=model, failed_at="-", error="-")


@cache
def pysd_run(model: str) -> pd.DataFrame:
    """Run of the PySD-compatible copy with its own parameters."""
    import pysd

    with tempfile.TemporaryDirectory() as t, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        path, data = prepare(model, Path(t), True)
        return pysd.read_vensim(str(path), data_files=data).run()


# --- microclimate -----------------------------------------------------------------------------------------------
def microclimate_comparison() -> pd.DataFrame:
    import pysd
    import xarray as xr

    import microclimate as mcm

    data = mcm.load_calibration(ROOT / "mc4_cal_tallinn.csv")
    fit = mcm.calibrate(data)
    model = "Submodel_MicroClimate_v4.mdl"
    with tempfile.TemporaryDirectory() as t, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        path, files = prepare(model, Path(t), True)
        m = pysd.read_vensim(str(path), data_files=files)
        sd = m.components._subscript_dict
        lam = xr.DataArray([[fit.lam[o][mcm.FEATURES.index(f)] for f in sd["urban features"]]
                            for o in sd["temperature outputs"]],
                           {"temperature outputs": sd["temperature outputs"], "urban features": sd["urban features"]},
                           ["temperature outputs", "urban features"])
        r = m.run(params={"CL Lambda UF": lam})
    t_idx = (YEARS - 2009) * 12  # model time in months from 2009
    cal = [list(YEARS).index(y) for y in (2019, 2030, 2040, 2050)]
    uf = mcm._feature_path(data, 1.0)  # [class, feature, year], PALM-4U pathway
    du = np.average(uf - uf[:, :, :1], axis=0, weights=data.area)
    cols = {_norm(c): c for c in r.columns}
    rows = []
    for f, feat in enumerate(mcm.FEATURES):
        lv = np.array([r.loc[t_idx, cols[_norm(f"LU UrbanFeature[{feat},{cl}]")]].to_numpy() for cl in data.classes])
        rel = np.abs(lv - uf[:, f]) / np.maximum(np.abs(uf[:, f]), 1e-12)
        rows.append(dict(variable=f"urban feature: {feat}", unit="relative", max_diff_calibration_years=rel[:, cal].max(),
                         max_diff_all_years=rel.max(), python_2050=np.nan, vensim_2050=np.nan))
        for o in mcm.OUTPUTS:
            v = r.loc[t_idx, f"CL TempChangeContribution[{o},{feat}]"].to_numpy()
            v = v - v[0]
            p = du[f] * fit.lam[o][f]
            rows.append(dict(variable=f"{o} contribution: {feat}", unit="K", max_diff_calibration_years=np.abs(v - p)[cal].max(),
                             max_diff_all_years=np.abs(v - p).max(), python_2050=p[-1], vensim_2050=v[-1]))
    return pd.DataFrame(rows)


# --- energy supply ----------------------------------------------------------------------------------------------
ES_PAIRS = {"pv_capacity_mwp": "ES InstalledCapacity PV", "heat_biomass_chp": "ES HeatSupply biomass",
            "heat_waste_chp": "ES HeatSupply waste", "heat_gas": "ES HeatSupply gas", "heat_oil": "ES HeatSupply oil",
            "heat_pump": "ES HeatSupply heatpump", "heat_electric_boiler": "ES HeatSupply electric",
            "power_pv": "ES PowerProduction PV", "power_fossil": "ES PowerProduction fossile",
            "power_total": "ES PowerProduction total", "dh_electricity_demand": "ED DHElectricityDemand",
            "total_electricity_demand": "ED TotalElectricityDemand", "net_imported_electricity": "ES NetImportedElectricity"}


def energy_supply_comparison() -> pd.DataFrame:
    import city_config as cc
    from energy_supply import run_energy_supply

    v = pysd_run("Submodel_EnergySupply_v4.mdl")
    es = copy.copy(cc.TALLINN.energy_supply)
    default = cc.EnergySupplyConfig()
    for name in ("policy_supply", "dh_boiler_efficiency", "waste_fossil_ef_t_per_gwh"):
        setattr(es, name, getattr(default, name))
    ed = {"years": YEARS, "pi": 1.0, "ED_CoreElectricityDemand": v.loc[YEARS, "ED CoreElectricityDemand"].to_numpy(),
          "ED_CoreHeatDemand": v.loc[YEARS, "ED CoreHeatDemand"].to_numpy()}
    p = run_energy_supply(dataclasses.replace(cc.TALLINN, energy_supply=es), ed)
    rows = []
    for a, b in ES_PAIRS.items():
        x, y = np.asarray(p[a], float), v.loc[YEARS, b].to_numpy()
        d = np.abs(x - y)
        rows.append(dict(python=a, vensim=b, max_abs_diff=d.max(), max_rel_diff=d.max() / max(np.abs(y).max(), 1e-12),
                         python_2050=x[-1], vensim_2050=y[-1]))
    return pd.DataFrame(rows)


# --- energy demand ----------------------------------------------------------------------------------------------
ED_TABLES = {"tallinn": "EN_MEADCityInput.xlsx", "south_westphalia": "EN_MEADCityInput_SouthWestphalia.xlsx"}
ED_PAIRS = {"EN finEN hh space heating Biomass": "hh_heating_biomass", "EN finEN hh space heating Solar": "hh_heating_solar",
            "EN finEN hh space heating DH": "hh_heating_dh", "EN finEN hh space heating electr": "hh_heating_electric",
            "EN finEN hh space heating fossil fuel": "hh_heating_fossil",
            "EN finEN hh cooling air condition electr": "hh_cooling_electric",
            "EN finEN hh other Biomass": "hh_other_biomass", "EN finEN hh other Solar": "hh_other_solar",
            "EN finEN hh other DH": "hh_other_dh", "EN finEN hh other electr": "hh_other_electric",
            "EN finEN hh other fuel": "hh_other_fossil", "Manufacturing": "manufacturing", "Agriculture": "agriculture",
            "Construction": "construction", "Service Sector": "total_services",
            "EN finEN freight Tr fuels": "freight_fossil", "EN finEN freight Tr electr": "freight_electric",
            "EN finEN freight Tr other": "freight_other"}


def cets_layout(src: Path, out: Path) -> Path:
    """The CETS sheet of ``src`` with every row the Vensim model reads (GET XLS LOOKUPS, fixed cells) moved to the
    cell of the published table, matched by row label; a row the city table lacks is zero (the refurbishment rows,
    unused at the model's refurbishment option 3)."""
    import openpyxl

    cells = {int(r) for r in re.findall(r"GET XLS LOOKUPS\('EN_MEADCityInput.xlsx' , 'CETS' ,'1', 'B(\d+)'\)",
                                        (ROOT / ED_MODEL).read_text(encoding="latin-1"))}
    ref = openpyxl.load_workbook(ROOT / "EN_MEADCityInput.xlsx", data_only=True)["CETS"]
    ws = openpyxl.load_workbook(src, data_only=True)["CETS"]
    rows = {ws.cell(r, 1).value: [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
            for r in range(1, ws.max_row + 1)}
    wb = openpyxl.Workbook()
    o = wb.active
    o.title = "CETS"
    for r in [1, *sorted(cells)]:
        label = ref.cell(r, 1).value
        for c, v in enumerate(rows.get(label, [label] + [0] * (len(rows["Time"]) - 1)), 1):
            o.cell(r, c, v)
    wb.save(out)
    return out


def energy_demand_comparison() -> pd.DataFrame:
    """Each city table run in the published Vensim model against energy_demand.py, PI = 1 (the table pathway)."""
    import pysd
    from run_model import get_city, run

    rows = []
    for city, table in ED_TABLES.items():
        with tempfile.TemporaryDirectory() as t, warnings.catch_warnings():
            warnings.simplefilter("ignore")
            shutil.copy(ROOT / ED_MODEL, Path(t) / ED_MODEL)
            cets_layout(ROOT / table, Path(t) / "EN_MEADCityInput.xlsx")
            v = pysd.read_vensim(str(Path(t) / ED_MODEL)).run(return_columns=list(ED_PAIRS))
        v.index = v.index.astype(int)
        p = run(get_city(city), 1.0)["energy_demand"]
        for a, b in ED_PAIRS.items():
            x, y = p.loc[YEARS, b].to_numpy(float), v.loc[YEARS, a].to_numpy(float)
            rows.append(dict(city=city, vensim=a, python=b, max_abs_diff=np.abs(x - y).max(), python_2050=x[-1],
                             vensim_2050=y[-1]))
    return pd.DataFrame(rows)


# --- land use ---------------------------------------------------------------------------------------------------
LU_YEARS = list(range(2024, 2051))
LU_COLS = ["Carbon Sequestration SWF CLUMondo", "LU Carbon sequestration of Interventions",
           "Emission Savings of all Wind Power Stations", "MI Wind Power Stations"]


@cache
def landuse_vensim() -> pd.DataFrame:
    """Vensim sink components (kt CO2 per year, positive = removal), gradual afforestation, all measures on: each
    measure as the difference of two runs that switch it off one after the other; the CLUMondo wind series split
    into the avoided grid emissions (Emission Savings of all Wind Power Stations) and the land part."""
    import pysd

    with tempfile.TemporaryDirectory() as t, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        path, _ = prepare(LU_MODEL, Path(t), True)
        m = pysd.read_vensim(str(path))
        off = {}
        runs = []
        for switch in ({}, {"lu_c_sequestration_wind_power_stations_lup": 0}, {"activatebacklanes": 0},
                       {"lu_c_sequestration_mixed_forest_lup": 0}):
            off |= switch
            runs.append(m.run(params={"activatebacklanes": 1, "fast_vs_grad_aff": 0, **off}, return_columns=LU_COLS))
    full, nowind, nobl, nomix = runs
    i, c = "LU Carbon sequestration of Interventions", C_KT
    out = pd.DataFrame({"baseline": (full["Carbon Sequestration SWF CLUMondo"] - full[i]) * c,
                        "afforestation": nomix[i] * c, "backlanes": (nowind[i] - nobl[i]) * c,
                        "mixed_forest": (nobl[i] - nomix[i]) * c, "wind_clumondo": (full[i] - nowind[i]) * c,
                        "wind_avoided": full["Emission Savings of all Wind Power Stations"] * c,
                        "turbines": full["MI Wind Power Stations"]})
    out["wind_land"] = out.wind_clumondo - out.wind_avoided
    out.index = out.index.astype(int)
    return out.loc[LU_YEARS]


C_KT = 44 / 12 * 1000  # MtC -> kt CO2


def landuse_python(profile: str) -> pd.DataFrame:
    """Python sink components with the same measures and the Vensim turbine count (as wind generation)."""
    import city_config as cc
    import landuse

    v = landuse_vensim()
    lu = dataclasses.replace(cc.SOUTH_WESTPHALIA.land_use, afforestation="gradual", policy_afforestation={},
                             policy_backlanes={}, policy_mixed_forest={}, wind_loss_profile=profile)
    turbines = np.array([v.turbines.get(y, 0.0) for y in landuse.YEARS])
    r = landuse.run_landuse(dataclasses.replace(cc.SOUTH_WESTPHALIA, land_use=lu), 1.0,
                            supply_results={"power_wind": turbines * landuse.MWH_PER_TURBINE / 1000})
    out = pd.DataFrame({k: np.asarray(r[f"sink_{k}"], float)
                        for k in ("baseline", "afforestation", "backlanes", "mixed_forest", "wind_land")},
                       index=landuse.YEARS)
    return out.loc[LU_YEARS]


def landuse_comparison() -> pd.DataFrame:
    """Per sink component: difference in 2024, largest difference 2025-2050, sums 2025-2050 and the 2030 values."""
    v = landuse_vensim()
    py = {p: landuse_python(p) for p in ("one_off", "direct_and_edge")}
    rows = []
    for k in ("baseline", "afforestation", "backlanes", "mixed_forest", "wind_land"):
        for p in (("one_off", "direct_and_edge") if k == "wind_land" else ("one_off",)):
            x, y = py[p][k], v[k]
            rows.append(dict(component=k, python_profile=p if k == "wind_land" else "-", diff_2024=x[2024] - y[2024],
                             max_abs_diff_from_2025=(x - y).abs().loc[2025:].max(), python_sum_from_2025=x.loc[2025:].sum(),
                             vensim_sum_from_2025=y.loc[2025:].sum(), python_2030=x[2030], vensim_2030=y[2030]))
    rows.append(dict(component="wind_avoided (Vensim only)", python_profile="-",
                     vensim_sum_from_2025=v.wind_avoided.loc[2025:].sum(), vensim_2030=v.loc[2030, "wind_avoided"]))
    return pd.DataFrame(rows)

# --- published data sets ----------------------------------------------------------------------------------------
def _vdfx_values(path: Path) -> np.ndarray:
    b = path.read_bytes()
    with np.errstate(invalid="ignore", over="ignore"):
        parts = [np.frombuffer(b[k:k + (len(b) - k) // 8 * 8], "<f8") for k in range(8)]
        parts += [np.frombuffer(b[k:k + (len(b) - k) // 4 * 4], "<f4").astype(float) for k in range(4)]
        a = np.concatenate(parts)
    return np.sort(a[np.isfinite(a)])


def _found(a: np.ndarray, x: float, rel: float = 2e-7) -> bool:
    i = np.searchsorted(a, x)
    return any(abs(a[j] - x) <= rel * max(abs(x), 1e-12) + 1e-12 for j in (i - 1, i) if 0 <= j < len(a))


def zenodo_check(zdir: Path) -> pd.DataFrame:
    """Share of the numbers of each rebuilt data file found in the published .vdfx data set."""
    pairs = [("Submodel_EnergySupply_v4.mdl", "ES_inputs.vdfx"), ("Submodel_MicroClimate_v4.mdl", "mc_cal.vdfx"),
             ("Submodel_Mobility_v10.mdl", "mob_inp.vdfx")]
    rows = []
    with tempfile.TemporaryDirectory() as t:
        for model, vdfx in pairs:
            a = _vdfx_values(zdir / ZENODO[model] / vdfx)
            with open(DATA[model](Path(t))) as fh:
                nums = [float(x) for r in list(csv.reader(fh))[1:] for x in r[1:] if x != ""]
            mdl_same = _text(zdir / ZENODO[model] / model) == _text(ROOT / model)
            rows.append(dict(model=model, concept_doi=f"10.5281/zenodo.{CONCEPT[model]}", version="1.0", data_set=vdfx,
                             numbers=len(nums), found=sum(_found(a, x) for x in nums), mdl_identical=mdl_same))
    return pd.DataFrame(rows)


ED_RECORD = "18421579"  # energy demand sub-model version 1.0 (concept DOI 10.5281/zenodo.18421578), EN_MEADCityInput.xlsx


def cets_check(zdir: Path) -> pd.DataFrame:
    """Rows of the CETS sheet of EN_MEADCityInput.xlsx that differ from the published energy demand record."""
    def rows(path):
        df = pd.read_excel(path, sheet_name="CETS", header=0, index_col=0)
        df = df.loc[df.index.notna(), [c for c in df.columns if isinstance(c, int)]].apply(pd.to_numeric, errors="coerce")
        return df.dropna(how="all")

    repo, pub = rows(ROOT / "EN_MEADCityInput.xlsx"), rows(zdir / ED_RECORD / "EN_MEADCityInput.xlsx")
    out = []
    for name in pub.index.intersection(repo.index):
        d = (repo.loc[name] - pub.loc[name]).abs().max()
        if d > 1e-9:
            out.append(dict(row=name, repository_2019=repo.loc[name, 2019], published_2019=pub.loc[name, 2019],
                            repository_2050=repo.loc[name, 2050], published_2050=pub.loc[name, 2050]))
    out.append(dict(row=f"rows compared: {len(pub.index.intersection(repo.index))}, differing: {len(out)}"))
    return pd.DataFrame(out)


# --- IESopt results -------------------------------------------------------------------------------------------
IESOPT_RECORD = "17608700"  # IESopt KNOWING supply results, 13 November 2025 (concept DOI 10.5281/zenodo.17608699)
IESOPT_FILES = {"tallinn": ("Supply_Data_Tallinn.xlsx", "Tallinn"), "naples": ("Supply_Data_Naples.xlsx", "Naples"),
                "south_westphalia": ("Supply_Data_SouthWestphalia.xlsx", "SWF")}
IESOPT_SCENARIOS = ("Base Year", "NY 2050", "HW 2050")
# supply-table row -> (sections of the IESopt yearly balance, names there); the first candidate that holds the
# table's values counts
_EL = ("Electricity Supply",)
_ELC = ("Electricity Capacity",)
_ALIASES = {"Biomass CHP el": ["Biomass CHP"], "Waste CHP el": ["Waste CHP"], "Biomethane CHP el": ["Biomethane CHP"],
            "Natural Gas CHP el": ["Natural Gas CHP", "Natrual Gas CHP", "Natural Gas PP"], "Peat CHP el": ["Peat CHP"],
            "Fuel Cell el": ["Fuel Cell"], "Hydro Run-Of-River": ["Hydro RoR"], "Fuel Oil PP": ["Fuel Oil PP", "Fuel Oil CHP"],
            "DH Fuel Oil Boiler": ["DH Fuel Oil Boiler", "Fuel Oil CHP"]}


def iesopt_balance(path: Path) -> dict:
    """Sheet 'Yearly balance' of an IESopt results workbook: {section: {name: (base year, NY 2050, HW 2050)}} (nan where
    a cell is empty). The sheet holds blocks side by side, each headed by a unit cell ('[GWh]', '[MW]') followed by
    the figure name and the three scenario columns."""
    import openpyxl

    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)["Yearly balance"].iter_rows(values_only=True))
    out, blocks, sec = {}, [], {}
    for row in rows:
        if "Base Year" in row:  # header row: unit column of each block and the positions of its scenario columns
            units = [i for i, v in enumerate(row) if isinstance(v, str) and v.startswith("[")]
            blocks = [(u, [row.index(c, u) for c in IESOPT_SCENARIOS]) for u in units]
            continue
        for u, cols in blocks:
            label, name = row[u], row[u + 1] if u + 1 < len(row) else None
            if isinstance(label, str):
                sec[u] = " ".join(label.split())
            if isinstance(name, str) and u in sec:
                vals = tuple(float(row[c]) if isinstance(row[c], (int, float)) else np.nan for c in cols)
                out.setdefault(sec[u], {})[name.strip()] = vals
    return out


def _candidates(cat: str, item: str) -> list[tuple[str, str]]:
    names = _ALIASES.get(item, [item])
    if cat == "ES ElectrictitySupply":
        names = {"Grid Connection": ["Elec. Imports", "Elec. Import"], "Battery": ["Battery Discharge"]}.get(item, names)
        return [(s, n) for s in _EL for n in names]
    if cat == "ES ElectricityCapacity":
        return [(s, n) for s in _ELC for n in names]
    if cat == "ES HeatSupply":
        return [("Heat Supply", n) for n in {"Heat Storage": ["Heat Storage Discharge"]}.get(item, names)]
    if cat == "ES HeatCapacity":
        return [(s, n) for s in ("Heat Capacity", "Hydrogen Capacity") for n in names]
    return {"ED CoreElectricityDemand": [("Electricity Demand", "Core Elec. Demand")],
            "ED CoreHeatDemand": [("Heat Demand", "Core Heat Demand")],
            "ED CoreH2Demand": [("Hydrogen Demand", "Core H2 Demand")],
            "ES ElDemand DH EB": [("Electricity Demand", "DH Electric Boiler")],
            "ES ElDemand DH HP": [("Electricity Demand", "DH Heat Pump")],
            "ES ElDemand Electrolyser": [("Electricity Demand", "Electrolyzer")]}.get(cat, [])


def _supply_rows(xlsx: Path) -> list[tuple[str, str, float, float]]:
    import openpyxl

    rows = []
    for r in openpyxl.load_workbook(xlsx, data_only=True)["ES_inputs"].iter_rows(values_only=True):
        r = [c for c in r if c is not None]
        if not r or r[0] == "Time":
            continue
        cat, item, vals = (r[0], r[1], r[2:4]) if isinstance(r[1], str) else (r[0], "", r[1:3])
        rows.append((cat, item, float(vals[0]), float(vals[1])))
    return rows


def iesopt_check(zdir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Supply tables of the repository against the IESopt yearly balances of the Zenodo record (2019 = base year,
    2050 = normal year NY 2050). Equal: within the rounding to whole numbers. Returns the summary per city and the
    rows that differ."""
    summary, diffs = [], []
    for city, (table, tag) in IESOPT_FILES.items():
        bal = iesopt_balance(zdir / IESOPT_RECORD / f"IESOPT KNOWING results {tag} - 20251113.xlsx")
        n = equal = missing = 0
        for cat, item, v19, v50 in _supply_rows(ROOT / table):
            found = [(s, nm, bal[s][nm]) for s, nm in _candidates(cat, item) if nm in bal.get(s, {})]
            if not found:
                missing += 1
                continue
            n += 1
            ok = [f for f in found if abs(np.nan_to_num(f[2][0]) - v19) <= 0.5 + 1e-9 and abs(f[2][1] - v50) <= 0.5 + 1e-9]
            if ok:
                equal += 1
            else:
                s, nm, ref = found[0]
                diffs.append(dict(city=city, row=f"{cat} {item}".strip(), table_2019=v19, iesopt_base_year=ref[0],
                                  table_2050=v50, iesopt_ny_2050=ref[1]))
        summary.append(dict(city=city, table=table, workbook=f"IESOPT KNOWING results {tag} - 20251113.xlsx",
                            rows_compared=n, equal=equal, not_in_workbook=missing))
    return pd.DataFrame(summary), pd.DataFrame(diffs)


def iesopt_monthly(path: Path, sheet: str) -> dict[str, pd.DataFrame]:
    """Monthly blocks ('ELECTRICITY', 'HEAT', ...) of an IESopt results sheet, MWh by month."""
    import openpyxl

    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)[sheet].iter_rows(values_only=True))
    out, block, hdr, data = {}, None, None, []
    for row in rows + [()]:
        cells = [v for v in row if v is not None]
        if len(cells) == 1 and isinstance(cells[0], str) and cells[0].isupper():
            block, hdr, data = cells[0], None, []
            continue
        if "#" in row and "Month" in row:
            hdr, block = row, block or "ELECTRICITY"  # the first block of some sheets has no title
            continue
        if hdr is not None and row and isinstance(row[hdr.index("#")], int):
            data.append(row)
        elif hdr is not None and data:
            cols = [(i, str(h).strip()) for i, h in enumerate(hdr) if h is not None]
            out[block] = pd.DataFrame({n: [r[i] for r in data] for i, n in cols}).set_index("Month")
            hdr, data = None, []
    return out


SWF_BALANCE = [  # (item, IESopt section of 'Yearly balance', IESopt row, model column, sign)
    ("core electricity demand", "Electricity Demand", "Core Elec. Demand", "ED_CoreElectricityDemand", 1),
    ("electrolyser", "Electricity Demand", "Electrolyzer", "electrolyser_electricity_demand", 1),
    ("district heat (heat pumps, electric boilers)", "Electricity Demand", ("DH Heat Pump", "DH Electric Boiler"),
     "dh_electricity_demand", 1),
    ("electricity demand without exports and storage", "Electricity Demand",
     ("Core Elec. Demand", "Electrolyzer", "DH Heat Pump", "DH Electric Boiler"), "total_electricity_demand", 1),
    ("battery charge - discharge", None, None, None, 1),
    ("local generation", None, None, None, 1),
    ("hydrogen demand", "Hydrogen Demand", "Core H2 Demand", "ED_CoreH2Demand", 1),
    ("imports", "Electricity Supply", "Elec. Imports", None, 1),
    ("exports", "Electricity Demand", "Elec. Exports", None, 1),
    ("net import", None, None, "net_imported_electricity", 1),
]


def _yearly_cells(path: Path) -> dict[tuple[str, str], tuple[str, float]]:
    """{(section, row name): (cell, value of NY 2050)} of the sheet 'Yearly balance' (first block, columns A-E)."""
    import openpyxl

    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["Yearly balance"]
    out, sec, col = {}, None, None
    for row in ws.iter_rows(max_col=5):
        vals = [c.value for c in row]
        if "NY 2050" in vals:
            col = vals.index("NY 2050")
            continue
        if isinstance(vals[0], str):
            sec = " ".join(vals[0].split())
        if col is not None and isinstance(vals[1], str) and isinstance(row[col].value, (int, float)):
            out[(sec, vals[1].strip())] = (row[col].coordinate, float(row[col].value))
    return out


def swf_balance(zdir: Path | None = None) -> pd.DataFrame:
    """Electricity and hydrogen balance of South Westphalia in 2050, PI = 1 (pkm methods centroid and mode_specific),
    against IESopt NY 2050 (sheet 'Yearly balance', cell given). Without ``zdir`` the IESopt columns are empty."""
    from run_model import run

    runs = {m: run("south_westphalia", 1.0, m) for m in ("centroid", "mode_specific")}
    cells = _yearly_cells(zdir / IESOPT_RECORD / "IESOPT KNOWING results SWF - 20251113.xlsx") if zdir else {}
    rows = []
    for item, sec, name, col, _ in SWF_BALANCE:
        r = {"item": item}
        for m, f in runs.items():
            frame = f["energy_supply"] if col in f["energy_supply"] else f["energy_demand"]
            r[f"model_{m}"] = float(frame.loc[2050, col]) if col else np.nan
        names = name if isinstance(name, tuple) else (name,)
        hits = [cells.get((sec, n)) for n in names if name is not None]
        if hits and all(hits):
            r["iesopt_ny_2050"] = sum(h[1] for h in hits)
            r["iesopt_cell"] = " + ".join(h[0] for h in hits)
        rows.append(r)
    df = pd.DataFrame(rows).set_index("item")
    for m in runs:  # the model has no storage: local generation = demand - net import
        demand = df.loc["electricity demand without exports and storage", f"model_{m}"]
        df.loc["local generation", f"model_{m}"] = demand - df.loc["net import", f"model_{m}"]
        df.loc["battery charge - discharge", f"model_{m}"] = 0.0
    if cells:
        supply = ("Battery Discharge", "Elec. Imports")
        v = {k: cells[("Electricity Supply" if k in supply else "Electricity Demand", k)]
             for k in ("Elec. Imports", "Elec. Exports", "Battery Charge", "Battery Discharge")}
        imp, exp = v["Elec. Imports"][1], v["Elec. Exports"][1]
        net_cell = f"{v['Elec. Imports'][0]} - {v['Elec. Exports'][0]}"
        df.loc["net import", ["iesopt_ny_2050", "iesopt_cell"]] = [imp - exp, net_cell]
        bat = v["Battery Charge"][1] - v["Battery Discharge"][1]
        df.loc["battery charge - discharge", ["iesopt_ny_2050", "iesopt_cell"]] = [
            bat, f"{v['Battery Charge'][0]} - {v['Battery Discharge'][0]}"]
        df.loc["local generation", ["iesopt_ny_2050", "iesopt_cell"]] = [
            df.loc["electricity demand without exports and storage", "iesopt_ny_2050"] + bat - (imp - exp),
            "demand + battery - net import"]
    return df.reset_index()


IESOPT_ITEMS = [("ELECTRICITY", "Solar", "PV"), ("ELECTRICITY", "Wind", "wind"),
                ("ELECTRICITY", "Electricity Imports", "imports"), ("ELECTRICITY", "Electricity exports", "exports"),
                ("ELECTRICITY", "Exogenous Electricity Demand", "core electricity demand"),
                ("HEAT", "Exogenous Heat Demand", "core heat demand"), ("HEAT", "DH heat pump", "heat from DH heat pumps")]
SUMMER = ["June", "July", "August"]


def iesopt_scenarios(zdir: Path) -> pd.DataFrame:
    """Normal year (NY) and heat-wave year (HW) 2050 of the IESopt results (GWh): annual totals and the share of the
    HW - NY difference that falls in June-August."""
    rows = []
    for city, (_, tag) in IESOPT_FILES.items():
        path = zdir / IESOPT_RECORD / f"IESOPT KNOWING results {tag} - 20251113.xlsx"
        ny, hw = iesopt_monthly(path, "Monthly_NY"), iesopt_monthly(path, "Monthly_HW")
        for block, col, name in IESOPT_ITEMS:
            if block not in ny or col not in ny[block] or col not in hw.get(block, {}):
                continue
            a, b = (pd.to_numeric(x[block][col]) / 1000 for x in (ny, hw))
            d = b - a
            rows.append(dict(city=city, item=name, ny_2050=a.sum(), hw_2050=b.sum(), hw_minus_ny=d.sum(),
                             of_which_jun_aug=d.loc[SUMMER].sum()))
    return pd.DataFrame(rows)

# --- report -----------------------------------------------------------------------------------------------------
def _md(df: pd.DataFrame) -> str:
    out = ["| " + " | ".join(df.columns) + " |", "|" + "|".join("---" for _ in df.columns) + "|"]
    for r in df.to_dict("records"):
        out.append("| " + " | ".join(f"{v:.3g}" if isinstance(v, float) else str(v) for v in r.values()) + " |")
    return "\n".join(out)


def _one_decimal(df: pd.DataFrame) -> pd.DataFrame:
    return df.apply(lambda c: c.map(lambda v: f"{v:,.1f}" if isinstance(v, float) else v)).replace("nan", "")


def replace_block(text: str, name: str, body: str) -> str:
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    a, rest = text.split(start, 1)
    _, b = rest.split(end, 1)
    return a + start + "\n" + body + end + b


def swf_balance_text(df: pd.DataFrame) -> str:
    """The South Westphalia 2050 balance in words: the difference of the net import split into demand, local
    generation and battery."""
    df = df.set_index("item") if "item" in df.columns else df
    v = df[["model_centroid", "model_mode_specific", "iesopt_ny_2050"]].apply(pd.to_numeric, errors="coerce")
    m, ms, io = v["model_centroid"], v["model_mode_specific"], v["iesopt_ny_2050"]
    d = m - io
    dem = "electricity demand without exports and storage"
    other = d[dem] - d["core electricity demand"]
    text = (
        f"- **Net import.** The model imports {m['net import']:,.1f} GWh net (pkm method `centroid`; `mode_specific` "
        f"{ms['net import']:,.1f} GWh), IESopt {'exports' if io['net import'] < 0 else 'imports'} "
        f"{abs(io['net import']):,.1f} GWh net (imports D8 minus exports D38). Of the difference of "
        f"{d['net import']:,.1f} GWh, {d[dem]:,.1f} GWh come from the demand (core electricity demand "
        f"{d['core electricity demand']:+,.1f} GWh, MAED-City CETS against the IESopt exogenous demand; electrolyser "
        f"and district heat {other:+,.1f} GWh), {-d['local generation']:,.1f} GWh from the lower local generation of "
        f"the model (the plants of the supply table with the yields of the model) and "
        f"{-io['battery charge - discharge']:,.1f} GWh from the battery losses that only IESopt has.\n"
        f"- **Electrolysis and district heat** follow the IESopt path (electrolyser electricity "
        f"{m['electrolyser']:,.1f} GWh, district-heat electricity "
        f"{m['district heat (heat pumps, electric boilers)']:,.1f} GWh). The hydrogen demand of the energy demand run "
        f"(industry, {m['hydrogen demand']:,.1f} GWh) is not the IESopt core hydrogen demand "
        f"({io['hydrogen demand']:,.1f} GWh); only the ratio of run to CETS hydrogen demand enters the electrolysis."
    )
    wrap = textwrap.TextWrapper(width=117, subsequent_indent="  ", break_on_hyphens=False)
    return "\n".join(wrap.fill(line) for line in text.split("\n"))


def main(argv: list[str] | None = None) -> int:
    import pysd

    ap = argparse.ArgumentParser()
    ap.add_argument("--zenodo", type=Path)
    a = ap.parse_args(argv)
    status = pd.DataFrame([{**check(m), "pysd_copy": "no"} for m in MODELS] +
                          [{**check(m, True), "pysd_copy": "yes"} for m in MODELS])
    blocks = {"pysd-status": f"PySD {pysd.__version__}.\n\n" + _md(status[["model", "pysd_copy", "failed_at", "error"]]),
              "microclimate": _md(microclimate_comparison()), "energy-supply": _md(energy_supply_comparison()),
              "energy-demand": _md(energy_demand_comparison()),
              "land-use": _md(_one_decimal(landuse_comparison()))}
    if a.zenodo:
        blocks["zenodo"] = _md(zenodo_check(a.zenodo))
        blocks["energy-demand-input"] = _md(cets_check(a.zenodo).fillna(""))
        summary, diffs = iesopt_check(a.zenodo)
        blocks["iesopt"] = _md(summary) + "\n\n" + _md(_one_decimal(diffs))
        blocks["iesopt-heat-wave"] = _md(_one_decimal(iesopt_scenarios(a.zenodo)))
        bal = swf_balance(a.zenodo)
        blocks["iesopt-swf-balance"] = _md(_one_decimal(bal).fillna("")) + "\n\n" + swf_balance_text(bal)
    s = DOC.read_text(encoding="utf-8")
    for name, body in blocks.items():
        s = replace_block(s, name, body + "\n")
        print(body, "\n")
    DOC.write_text(s, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
