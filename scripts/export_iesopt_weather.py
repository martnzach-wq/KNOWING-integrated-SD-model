"""
Data for the IESopt weather-year layer of the dashboard (variant A: markers in the climate band and the 2050
range of the energy system, labelled as weather-year variability; docs/handover_dashboard_iesopt.md).

Reads the IESopt results of Zenodo 10.5281/zenodo.17608699 (record 17608700; not in this repository, about 7 MB
per city) and writes

    outputs/iesopt_weather_years.csv   city, scenario (NY 2050 / HW 2050), weather year (sheet READ)
    outputs/iesopt_2050_range.csv      city, item, unit, NY 2050, HW 2050, HW - NY, of which June-August (GWh,
                                       monthly sheets); net import = imports - exports
    outputs/iesopt_model_2050.csv      city, model net import and emissions 2050 at PI = 0 and 1, grid emission
                                       factor 2050 of the configuration, and the HW - NY change of the net import
                                       priced at that factor (estimate: the model does not run the HW system)
    outputs/iesopt_climate_band.csv    South Westphalia: heat days, tropical nights and JJA mean tmax of the
                                       weather years in each member (GCM x SSP) of the heat-health climate driver,
                                       with the member's band 2024-2050 and the percentile of the weather year

    python scripts/export_iesopt_weather.py --zenodo DIR
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import openpyxl
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import port_verification as pv  # noqa: E402
from run_model import ROOT, get_city, run  # noqa: E402

OUT = ROOT / "outputs"
CLIMATE = ROOT / "data" / "heat_health_swf" / "climate_driver.csv"
INDICATORS = ["heat_days", "tropical_nights", "jja_tmax_mean"]


def _workbook(zdir: Path, tag: str) -> Path:
    return zdir / pv.IESOPT_RECORD / f"IESOPT KNOWING results {tag} - 20251113.xlsx"


def weather_years(zdir: Path) -> pd.DataFrame:
    rows = []
    for city, (_, tag) in pv.IESOPT_FILES.items():
        ws = openpyxl.load_workbook(_workbook(zdir, tag), read_only=True, data_only=True)["READ"]
        for r in ws.iter_rows(values_only=True):
            r = [c for c in r if c is not None]
            if len(r) >= 2 and isinstance(r[0], str) and r[0].startswith("Weather Year"):
                rows.append(dict(city=city, scenario=r[0].split("(")[1].rstrip(")"), weather_year=int(r[1])))
    return pd.DataFrame(rows)


def range_2050(zdir: Path) -> pd.DataFrame:
    df = pv.iesopt_scenarios(zdir)
    df.insert(2, "unit", "GWh")
    net = []
    for city, g in df.groupby("city", sort=False):
        g = g.set_index("item")
        if {"imports", "exports"} <= set(g.index):
            d = g.loc["imports", ["ny_2050", "hw_2050", "hw_minus_ny", "of_which_jun_aug"]] - \
                g.loc["exports", ["ny_2050", "hw_2050", "hw_minus_ny", "of_which_jun_aug"]]
            net.append(dict(city=city, item="net import", unit="GWh", **d.to_dict()))
    return pd.concat([df, pd.DataFrame(net)], ignore_index=True)


def model_2050(rng: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for city in pv.IESOPT_FILES:
        cfg = get_city(city)
        ef = cfg.energy_supply.grid_emission_factor.get(2050)
        d_net = rng[(rng.city == city) & (rng.item == "net import")].hw_minus_ny.iloc[0]
        row = dict(city=city, grid_emission_factor_2050_kg_per_kwh=ef, hw_minus_ny_net_import_gwh=d_net,
                   hw_minus_ny_emissions_kt_estimate=d_net * ef)
        for pi in (0.0, 1.0):
            es = run(cfg, pi)["energy_supply"]
            tag = "pi0" if pi == 0 else "pi1"
            row[f"model_net_import_2050_gwh_{tag}"] = es.loc[2050, "net_imported_electricity"]
            row[f"model_emissions_2050_kt_{tag}"] = es.loc[2050, "total_emissions_kt"]
        rows.append(row)
    return pd.DataFrame(rows)


def climate_band(years: pd.DataFrame) -> pd.DataFrame:
    wy = years[years.city == "south_westphalia"].set_index("scenario").weather_year
    d = pd.read_csv(CLIMATE)
    rows = []
    for (gcm, ssp), g in d.groupby(["gcm", "ssp"]):
        g = g.set_index("year")
        for ind in INDICATORS:
            s = g[ind]
            row = dict(gcm=gcm, ssp=ssp, indicator=ind, band_min=s.min(), band_max=s.max())
            for scen, y in wy.items():
                key = scen.split()[0].lower()
                row[f"{key}_weather_year"] = y
                row[f"{key}_value"] = s.get(y)
                row[f"{key}_percentile"] = (s <= s.get(y)).mean() if y in s.index else None
            rows.append(row)
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zenodo", type=Path, required=True, help="directory with the subdirectory 17608700")
    a = ap.parse_args(argv)
    years = weather_years(a.zenodo)
    rng = range_2050(a.zenodo)
    for name, df in {"iesopt_weather_years": years, "iesopt_2050_range": rng, "iesopt_model_2050": model_2050(rng),
                     "iesopt_climate_band": climate_band(years)}.items():
        df.to_csv(OUT / f"{name}.csv", index=False, float_format="%.6g")
        print(f"-> outputs/{name}.csv")
        print(df.round(2).to_string(index=False), "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
