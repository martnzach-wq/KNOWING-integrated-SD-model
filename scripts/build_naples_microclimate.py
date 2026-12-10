"""Microclimate calibration table of Naples from the PALM-4U runs of KNOWING D3.4/D3.5 (Zenodo
10.5281/zenodo.18329617) -> mc4_cal_naples.csv (format of mc4_cal_tallinn.csv).

Run: python scripts/build_naples_microclimate.py --palm <dir with Naples/> --lau <LAU_RG_01M_2021_4326.parquet>
Needs xarray, netCDF4 and geopandas (not dependencies of the model).

The archive holds one hot summer day (3/4 August 2013, 10 m grid, 12 x 9 km) for three runs:
- Reference_scenario: current state;
- Future_scenario1: the same static driver as the reference; its difference to the reference is turbulent noise;
- Future_scenario2: the SECAP greening areas (D3.4 section 5.3.5), paved cells replaced by shrubs.

The table has one class, the land of the municipality (GISCO LAU 2021, IT_063049) inside the PALM domain. 2019 is
the reference; 2030, 2040 and 2050 carry the greening run, so the within-class fit of microclimate.calibrate gives the
coefficient of the sealed area; trees and buildings do not change in the runs and get no coefficient.

- tmax: maximum over 12-17 h local time (10-15 UTC) of the hourly 2 m air temperature, mean over open land cells
  (no buildings, no water);
- tmin: minimum over 4-7 h local time (02-05 UTC), same cells;
- greening effect: the change of the greening run within 300 m of a greened cell; beyond 300 m the run differs from
  the reference by noise only (the noise run gives the same spread), so that part is set to zero.
"""

import argparse
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "mc4_cal_naples.csv"
CLASS = "Naples municipality in the PALM-4U domain"
NEAR_M = 300.0
DAY_UTC, NIGHT_UTC = (10, 11, 12, 13, 14, 15), (2, 3, 4, 5)


def _fmt(v: float) -> str:
    return f"{v:.6f}".replace(".", ",")


def main(argv=None):
    import geopandas as gpd
    import xarray as xr
    from scipy import ndimage
    from shapely import contains_xy

    a = argparse.ArgumentParser()
    a.add_argument("--palm", required=True)
    a.add_argument("--lau", required=True)
    args = a.parse_args(argv)
    root = Path(args.palm) / "Naples"
    runs = {"ref": "Reference_scenario", "noise": "Future_scenario1", "green": "Future_scenario2"}
    static = {k: xr.open_dataset(root / v / "INPUT" / "KNOWING_Naples_static") for k, v in runs.items()}
    temp = {
        k: xr.open_dataset(root / v / "OUTPUT" / "KNOWING_Naples_av_xy.000.nc")["ta_2m*_xy"].values[:, 0]
        for k, v in runs.items()
    }
    ref = static["ref"]
    # domain origin (lower-left corner, EPSG:32633) from the archive README
    x = 432500.0 + ref.x.values
    y = 4518000.0 + ref.y.values
    xx, yy = np.meshgrid(x, y)
    lau = gpd.read_parquet(args.lau)
    city = lau[lau.GISCO_ID == "IT_063049"].to_crs(32633).geometry.union_all()
    inside = contains_xy(city, xx, yy)

    building = ~np.isnan(ref.buildings_2d.values)
    water = ~np.isnan(ref.water_type.values)
    paved = {k: ~np.isnan(s.pavement_type.values) for k, s in static.items()}
    if (paved["noise"] != paved["ref"]).any():
        raise ValueError("the noise run should have the static driver of the reference")
    greened = paved["ref"] & ~paved["green"]
    land = inside & ~water
    open_land = land & ~building

    hour_utc = (np.arange(temp["ref"].shape[0]) + 7) % 24  # hourly means, first one ends 07 UTC
    day, night = np.isin(hour_utc, DAY_UTC), np.isin(hour_utc, NIGHT_UTC)
    stats = {
        "tmax": {k: t[day].max(axis=0) for k, t in temp.items()},
        "tmin": {k: t[night].min(axis=0) for k, t in temp.items()},
    }
    near = ndimage.distance_transform_edt(~greened) * 10.0 < NEAR_M
    n_land = land.sum()
    sealed_ref = 100 * (building | paved["ref"])[land].sum() / n_land
    sealed_green = 100 * (building | paved["green"])[land].sum() / n_land
    bldg_pct = 100 * building[land].sum() / n_land
    height = float(np.nanmean(ref.buildings_2d.values[land & building]))
    level, effect, noise = {}, {}, {}
    for o, s in stats.items():
        level[o] = float(s["ref"][open_land].mean())
        effect[o] = float((s["green"] - s["ref"])[open_land & near].sum() / open_land.sum())
        noise[o] = float((s["noise"] - s["ref"])[open_land].mean())

    years = ["2019", "2030", "2040", "2050"]
    rows = ["Time;;;;;;;" + ";".join(years)]

    def row(name, values, sub=""):
        lead = f"{name};{sub};{CLASS}" if sub else f"{name};{CLASS};"
        rows.append(lead + ";;;;;" + ";".join(_fmt(v) for v in values))

    row("LU Sealed area percentage", [sealed_ref] + [sealed_green] * 3)
    row("LU Buildings area percentage", [bldg_pct] * 4)
    row("LU Buildings height", [height] * 4)
    row("LU Young Trees", [0.0] * 4)
    row("LU Mature Trees", [0.0] * 4)
    row("LU Percentage of city area", [100.0] * 4)
    for o in ("tmax", "tmin"):
        row("CL TempOutput", [level[o]] + [level[o] + effect[o]] * 3, sub=o)
    OUT.write_text("\n".join(rows) + "\n", encoding="utf-8")

    land_ha = n_land / 100
    print(f"municipal land in the domain {land_ha:.0f} ha, city area {city.area / 1e4:.0f} ha")
    print(f"greened paved cells in the municipality {(greened & land).sum() / 100:.1f} ha "
          f"(domain {greened.sum() / 100:.1f} ha); sealed {sealed_ref:.2f} -> {sealed_green:.2f} %")
    for o in stats:
        print(f"{o}: level {level[o]:.2f} C, greening effect {effect[o]:+.4f} K "
              f"({effect[o] / (sealed_green - sealed_ref):+.4f} K per pp sealed), noise run {noise[o]:+.4f} K")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
