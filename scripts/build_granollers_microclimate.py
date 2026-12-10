"""Microclimate calibration table of Granollers from the PALM-4U runs of KNOWING D3.4 (Zenodo
10.5281/zenodo.18328226) -> mc4_cal_granollers.csv (format of mc4_cal_tallinn.csv).

Run: python scripts/build_granollers_microclimate.py --palm <dir with Granollers/> --lau <LAU_RG_01M_2021_4326.parquet>
Needs xarray, netCDF4 and geopandas (not dependencies of the model).

The archive holds one hot summer day (21/22 July 2013, 10 m grid, 12 x 12 km) for two runs:
- Reference_scenario: current state;
- Future_scenario: the Granollers Connecta Natura measures B2-B4 (Parc del Congost, naturalised sectors, green
  connector): 2.12 ha of paving turned into vegetation and 18 cells of new trees.

There is no run with an identical static driver, so the turbulent noise is estimated by a placebo test: the mask of
changed cells is moved to random places of the domain (seeded) and the same statistic is taken there.

The table has one class, the land of the municipality (GISCO LAU 2021, ES_08096) inside the PALM domain. 2019 is
the reference; 2030, 2040 and 2050 carry the future run, so the within-class fit of microclimate.calibrate gives the
coefficient of the sealed area.

- tmax: maximum over 12-17 h local time (10-15 UTC) of the hourly 2 m air temperature, mean over open land cells
  (no buildings, no water);
- tmin: minimum over 4-7 h local time (02-05 UTC), same cells;
- effect: the change of the future run within 50 m of a changed cell; beyond 50 m the change lies within the placebo
  spread, so that part is set to zero. The tmax change does not differ from the placebo at the changed cells, and
  is set to zero (decision K40 of knowing-city-dashboards).
"""

import argparse
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "mc4_cal_granollers.csv"
CLASS = "Granollers municipality in the PALM-4U domain"
NEAR_M = 50.0
DAY_UTC, NIGHT_UTC = (10, 11, 12, 13, 14, 15), (2, 3, 4, 5)
ORIGIN = (434300.0, 4600200.0)  # lower-left corner of the domain, EPSG:25831 (archive README)
PLACEBO_N, SEED = 40, 1
TMAX_ZERO = True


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
    root = Path(args.palm) / "Granollers"
    static = {
        "ref": xr.open_dataset(root / "Reference_scenario" / "INPUT" / "INPUT" / "KNOWING_Granollers_static"),
        "fut": xr.open_dataset(root / "Future_scenario" / "INPUT" / "KNOWING_Granollers_static"),
    }
    temp = {
        k: xr.open_dataset(root / v / "OUTPUT" / "KNOWING_Granollers_av_xy.000.nc")["ta_2m*_xy"].values[:, 0]
        for k, v in (("ref", "Reference_scenario"), ("fut", "Future_scenario"))
    }
    ref = static["ref"]
    x = ORIGIN[0] + ref.x.values
    y = ORIGIN[1] + ref.y.values
    xx, yy = np.meshgrid(x, y)
    lau = gpd.read_parquet(args.lau)
    city = lau[lau.GISCO_ID == "ES_08096"].to_crs(25831).geometry.union_all()
    inside = contains_xy(city, xx, yy)

    building = ~np.isnan(ref.buildings_2d.values)
    water = ~np.isnan(ref.water_type.values)
    paved = {k: ~np.isnan(s.pavement_type.values) for k, s in static.items()}
    lad = {k: np.nan_to_num(s.lad.values).sum(axis=0) for k, s in static.items()}
    unpaved = paved["ref"] & ~paved["fut"]
    if (paved["fut"] & ~paved["ref"]).any():
        raise ValueError("the future run should not pave cells")
    changed = unpaved | (lad["fut"] != lad["ref"])
    land = inside & ~water
    open_land = land & ~building

    hour_utc = (np.arange(temp["ref"].shape[0]) + 7) % 24  # hourly means, first one ends 07 UTC
    day, night = np.isin(hour_utc, DAY_UTC), np.isin(hour_utc, NIGHT_UTC)
    stats = {
        "tmax": {k: t[day].max(axis=0) for k, t in temp.items()},
        "tmin": {k: t[night].min(axis=0) for k, t in temp.items()},
    }
    diff = {o: s["fut"] - s["ref"] for o, s in stats.items()}

    def near_mean(mask):
        near = ndimage.distance_transform_edt(~mask) * 10.0 < NEAR_M
        return {o: float(d[(~building & ~water) & near].mean()) for o, d in diff.items()}

    # placebo: the mask of changed cells at random places of the domain
    ys, xs = np.where(changed)
    patch = changed[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    rng = np.random.default_rng(SEED)
    placebo = {o: [] for o in diff}
    for _ in range(PLACEBO_N):
        m = np.zeros_like(changed)
        py = rng.integers(100, changed.shape[0] - patch.shape[0] - 100)
        px = rng.integers(100, changed.shape[1] - patch.shape[1] - 100)
        m[py : py + patch.shape[0], px : px + patch.shape[1]] = patch
        for o, v in near_mean(m).items():
            placebo[o].append(v)
    actual = near_mean(changed)

    near = ndimage.distance_transform_edt(~changed) * 10.0 < NEAR_M
    n_land = land.sum()
    sealed_ref = 100 * (building | paved["ref"])[land].sum() / n_land
    sealed_fut = 100 * (building | paved["fut"])[land].sum() / n_land
    bldg_pct = 100 * building[land].sum() / n_land
    height = float(np.nanmean(ref.buildings_2d.values[land & building]))
    level, effect = {}, {}
    for o, s in stats.items():
        level[o] = float(s["ref"][open_land].mean())
        effect[o] = float(diff[o][open_land & near].sum() / open_land.sum())
    measured_tmax = effect["tmax"]
    if TMAX_ZERO:
        effect["tmax"] = 0.0

    years = ["2019", "2030", "2040", "2050"]
    rows = ["Time;;;;;;;" + ";".join(years)]

    def row(name, values, sub=""):
        lead = f"{name};{sub};{CLASS}" if sub else f"{name};{CLASS};"
        rows.append(lead + ";;;;;" + ";".join(_fmt(v) for v in values))

    row("LU Sealed area percentage", [sealed_ref] + [sealed_fut] * 3)
    row("LU Buildings area percentage", [bldg_pct] * 4)
    row("LU Buildings height", [height] * 4)
    row("LU Young Trees", [0.0] * 4)
    row("LU Mature Trees", [0.0] * 4)
    row("LU Percentage of city area", [100.0] * 4)
    for o in ("tmax", "tmin"):
        row("CL TempOutput", [level[o]] + [level[o] + effect[o]] * 3, sub=o)
    OUT.write_text("\n".join(rows) + "\n", encoding="utf-8")

    print(f"municipal land in the domain {n_land / 100:.0f} ha, city area {city.area / 1e4:.0f} ha")
    print(f"unpaved cells {(unpaved & land).sum() / 100:.2f} ha in the municipality ({unpaved.sum() / 100:.2f} ha "
          f"domain), tree cells added {int((lad['fut'] > lad['ref']).sum())}; sealed {sealed_ref:.2f} -> "
          f"{sealed_fut:.2f} %")
    for o in stats:
        p = np.array(placebo[o])
        print(f"{o}: within {NEAR_M:.0f} m {actual[o]:+.3f} K, placebo {p.mean():+.3f} +- {p.std():.3f} K")
    print(f"tmax: level {level['tmax']:.2f} C, measured city effect {measured_tmax:+.5f} K, used {effect['tmax']:+.5f}")
    print(f"tmin: level {level['tmin']:.2f} C, city effect {effect['tmin']:+.5f} K "
          f"({effect['tmin'] / (sealed_fut - sealed_ref):+.4f} K per pp sealed)")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
