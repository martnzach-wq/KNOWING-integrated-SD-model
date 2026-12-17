"""
microclimate_checks_tallinn.py

Checks of the Tallinn microclimate calibration (paper Task E1, docs/handover_paper.md):

1. city-average changes of the PALM-4U class table (mc4_cal_tallinn.csv) against the means of the PALM-4U
   scenario rasters (Zenodo 10.5281/zenodo.25017130, corrected Tmax 2040), for the whole domain, land and water
   (optional, --rasters <dir with Tmax_ref.tif ... Tmin_2050.tif>; needs rasterio and scipy), and within the city
   boundary of Tallinn, all cells and land cells (optional, --boundary <GISCO LAU 2021 GeoParquet, EPSG:4326,
   LAU_RG_01M_2021_4326.parquet>; needs shapely);
2. common cooling: the rasters split into a large-scale part (Gaussian filter, sigma 1 km) and the local rest;
3. robustness of the feature coefficients: the within-class fit of the model, the fit with a cooling term per year
   common to all classes, leave one class out, and the pooled fit of the Vensim structure (one shift per output,
   no class effects);
4. the class "industrial, commercial, public, military and private units": contributions of the SD model by feature
   (lambda x change of the feature, with and without the output scale) and the PALM-4U values of the class, for
   2030, 2040 and 2050 (paper/fig2_tallinn_class_industrial.csv).

Writes data/microclimate_checks_tallinn/*.csv and paper/fig2_tallinn_class_industrial.csv.
Run (repository root): python scripts/microclimate_checks_tallinn.py [--rasters <dir> [--boundary <parquet>]]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import microclimate as mcm  # noqa: E402
from city_config import TALLINN  # noqa: E402

OUT = ROOT / "data" / "microclimate_checks_tallinn"
PAPER = ROOT / "paper"
INDUSTRIAL = "industrial commercial public military and private units"
YEARS = mcm.CAL_YEARS[1:]
LAND_RANGE_K = 6.0  # water cells: daily range Tmax - Tmin of the reference run below 6 K


def class_table_means(data: mcm.MicroclimateData) -> pd.DataFrame:
    rows = []
    for o in mcm.OUTPUTS:
        t = data.temp[o]
        for j, y in enumerate(mcm.CAL_YEARS):
            rows.append({"source": "class table (area-weighted)", "output": o, "year": y,
                         "level_K": float(np.average(t[:, j], weights=data.area)),
                         "change_K": float(np.average(t[:, j] - t[:, 0], weights=data.area))})
    return pd.DataFrame(rows)


def city_mask(boundary: Path, raster: Path) -> np.ndarray:
    """Cells of the raster grid inside the LAU boundary of Tallinn (GISCO LAU 2021)."""
    import rasterio
    import shapely
    from rasterio import features, warp

    lau = pd.read_parquet(boundary, columns=["CNTR_CODE", "LAU_NAME", "Shape"])
    row = lau[(lau.CNTR_CODE == "EE") & (lau.LAU_NAME == "Tallinn")].iloc[0]
    geom = shapely.geometry.mapping(shapely.from_wkb(row.Shape))
    with rasterio.open(raster) as r:
        geom = warp.transform_geom("EPSG:4326", r.crs, geom)
        return features.rasterize([(geom, 1)], out_shape=r.shape, transform=r.transform, fill=0).astype(bool)


def raster_means(directory: Path, boundary: Path | None = None) -> pd.DataFrame:
    from scipy import ndimage

    import rasterio

    def read(name: str) -> np.ndarray:
        with rasterio.open(directory / f"{name}.tif") as r:
            a = r.read(1).astype(float)
        a[a < -1e30] = np.nan
        return a

    tx, tn = read("Tmax_ref"), read("Tmin_ref")
    masks = {"domain": np.isfinite(tx), "land": (tx - tn) >= LAND_RANGE_K, "water": (tx - tn) < LAND_RANGE_K}
    if boundary is not None:
        city = city_mask(boundary, directory / "Tmax_ref.tif")
        masks |= {"city": city & masks["domain"], "city land": city & masks["land"]}
    rows = []
    for o, name in (("tmax", "Tmax"), ("tmin", "Tmin")):
        ref = read(f"{name}_ref")
        for m, mask in masks.items():
            rows.append({"source": f"rasters, {m}", "output": o, "year": 2019, "level_K": float(np.nanmean(ref[mask])),
                         "change_K": 0.0, "large_scale_K": 0.0, "local_K": 0.0, "share_changed": np.nan})
        for y in YEARS:
            d = read(f"{name}_{y}") - ref
            ok = np.isfinite(d)
            large = ndimage.gaussian_filter(np.where(ok, d, 0.0), 100) / np.maximum(
                ndimage.gaussian_filter(ok.astype(float), 100), 1e-12)  # sigma 100 cells = 1 km
            for m, mask in masks.items():
                k = mask & ok
                rows.append({"source": f"rasters, {m}", "output": o, "year": y,
                             "level_K": float(np.nanmean(ref[k] + d[k])), "change_K": float(d[k].mean()),
                             "large_scale_K": float(large[k].mean()), "local_K": float((d - large)[k].mean()),
                             "share_changed": float((np.abs(d[k]) > 0.01).mean()), "cells": int(k.sum())})
    return pd.DataFrame(rows)


def fit(data: mcm.MicroclimateData, year_terms: bool = False, drop: str | None = None) -> dict:
    """Weighted within-class least squares; optionally with one cooling term per year common to all classes."""
    keep = [i for i, c in enumerate(data.classes) if c != drop]
    du = (data.uf - data.uf[:, :, :1])[keep][:, :, 1:].transpose(0, 2, 1).reshape(-1, len(mcm.FEATURES))
    w = np.repeat(data.area[keep], len(YEARS))
    if year_terms:
        du = np.hstack([du, np.tile(np.eye(len(YEARS)), (len(keep), 1))])
    out = {}
    for o in mcm.OUTPUTS:
        t = data.temp[o][keep]
        dt = (t - t[:, :1])[:, 1:].ravel()
        sw = np.sqrt(w)
        out[o] = np.linalg.lstsq(du * sw[:, None], dt * sw, rcond=None)[0]
    return out


def pooled_fit(data: mcm.MicroclimateData) -> dict:
    """Vensim structure (Submodel_MicroClimate_v4.mdl): T = PeakSummerTemp + TempShift[o] + sum lambda x UF, weighted
    by the class share of the city area, all classes and years pooled, with the 1.6 K trend of PeakSummerTemp taken
    out of the PALM-4U temperatures as in a literal Vensim calibration (the PALM-4U runs share one forcing, so the
    trend is not in the data; microclimate.calibrate(method="pooled") leaves it out)."""
    n_c, _, n_t = data.uf.shape
    x = data.uf.transpose(0, 2, 1).reshape(-1, len(mcm.FEATURES))
    x = np.hstack([x, np.ones((len(x), 1))])
    met = mcm.PEAK_TREND_K * (np.array(mcm.CAL_YEARS) - 2019) / 41.0
    w = np.sqrt(np.repeat(data.area, n_t))
    return {o: np.linalg.lstsq(x * w[:, None], (data.temp[o] - met[None, :]).ravel() * w, rcond=None)[0][:-1]
            for o in mcm.OUTPUTS}


def coefficient_table(data: mcm.MicroclimateData) -> pd.DataFrame:
    variants = {"within": fit(data), "within + year terms": fit(data, year_terms=True),
                "pooled with the mdl trend in the data (E1)": pooled_fit(data),
                "pooled (microclimate.calibrate)": mcm.calibrate(data, "pooled").lam,
                "joint, change weight 1 (microclimate.calibrate)": mcm.calibrate(data, "joint").lam,
                "Vensim mc1.cin (model)": {o: np.asarray(v, dtype=float) for o, v in TALLINN.microclimate.lam.items()}}
    for c in data.classes:
        variants[f"leave out: {c}"] = fit(data, drop=c)
    rows = []
    for v, lam in variants.items():
        for o in mcm.OUTPUTS:
            row = {"variant": v, "output": o}
            row.update({f: float(lam[o][k]) for k, f in enumerate(mcm.FEATURES)})
            if len(lam[o]) > len(mcm.FEATURES):
                row.update({f"year term {y}": float(lam[o][len(mcm.FEATURES) + j]) for j, y in enumerate(YEARS)})
            rows.append(row)
    return pd.DataFrame(rows)


def industrial_panel(data: mcm.MicroclimateData) -> pd.DataFrame:
    mc = TALLINN.microclimate
    lam = ({o: np.asarray(v, dtype=float) for o, v in mc.lam.items()} if mc.lam
           else mcm.calibrate(data, mc.fit_method, mc.change_weight).lam)
    scale = mc.output_scale
    i = data.classes.index(INDUSTRIAL)
    rows = []
    for j, y in enumerate(mcm.CAL_YEARS[1:], start=1):
        for o in mcm.OUTPUTS:
            for k, f in enumerate(mcm.FEATURES):
                du = data.uf[i, k, j] - data.uf[i, k, 0]
                rows.append({"year": y, "output": o, "item": f, "feature_change": du,
                             "contribution_K": lam[o][k] * du, "contribution_scaled_K": lam[o][k] * du * scale[o]})
            total = float(lam[o] @ (data.uf[i, :, j] - data.uf[i, :, 0]))
            rows.append({"year": y, "output": o, "item": "SD model, sum of features", "feature_change": np.nan,
                         "contribution_K": total, "contribution_scaled_K": total * scale[o]})
            rows.append({"year": y, "output": o, "item": "PALM-4U class change", "feature_change": np.nan,
                         "contribution_K": data.temp[o][i, j] - data.temp[o][i, 0], "contribution_scaled_K": np.nan})
    df = pd.DataFrame(rows)
    df.insert(0, "class", "Industrial, commercial, public, military and private units")
    df["class_area_pct"] = data.area[i]
    return df


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--rasters", type=Path, help="directory with the PALM-4U rasters of Zenodo 10.5281/zenodo.25017130")
    a.add_argument("--boundary", type=Path, help="GISCO LAU 2021 GeoParquet (EPSG:4326) with the boundary of Tallinn")
    args = a.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    data = mcm.load_calibration(ROOT / "mc4_cal_tallinn.csv")
    means = class_table_means(data)
    if args.rasters:
        means = pd.concat([means, raster_means(args.rasters, args.boundary)], ignore_index=True)
        means.round(4).to_csv(OUT / "city_means.csv", index=False)
    coef = coefficient_table(data)
    coef.round(5).to_csv(OUT / "coefficients.csv", index=False)
    panel = industrial_panel(data)
    panel.round(5).to_csv(PAPER / "fig2_tallinn_class_industrial.csv", index=False)
    pd.set_option("display.width", 200)
    print(means.round(3).to_string(index=False))
    print(coef[~coef.variant.str.startswith("leave out")].round(4).to_string(index=False))
    lo = coef[coef.variant.str.startswith("leave out")].groupby("output")[mcm.FEATURES].agg(["min", "max"])
    print("leave one class out, range:\n", lo.round(4).T.to_string())
    print(panel.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
