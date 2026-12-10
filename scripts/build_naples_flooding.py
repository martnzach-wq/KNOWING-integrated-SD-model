"""SFINCS flood statistics of Naples (KNOWING D3.4, Zenodo 10.5281/zenodo.17689560) within the municipal boundary
(GISCO LAU 2021, IT_063049) -> data/flooding_naples/sfincs_naples.csv.

Run: python scripts/build_naples_flooding.py --rasters <dir with REG_GRID_*.tif> --lau <LAU_RG_01M_2021_4326.parquet>
Needs rasterio and geopandas (not dependencies of the model). The rasters hold the maximum flood depth (m) on a 30 m
grid, cells below 0.05 m are empty; permanent water is removed.
"""

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data" / "flooding_naples" / "sfincs_naples.csv"


def main(argv=None):
    import geopandas as gpd
    import rasterio
    from rasterio.mask import mask

    a = argparse.ArgumentParser()
    a.add_argument("--rasters", required=True)
    a.add_argument("--lau", required=True)
    args = a.parse_args(argv)
    lau = gpd.read_parquet(args.lau)
    naples = lau[lau.GISCO_ID == "IT_063049"].to_crs(32633)
    rows = []
    for f in sorted(Path(args.rasters).glob("REG_GRID_*.tif")):
        scenario = re.search(r"REG_GRID_(baseline|ssp\d+(?:_heslr)?_\d{4})", f.name).group(1)
        measure = "none"
        if "enh_urb_infil" in f.name:
            measure = "sponge_city"
        elif "secap_infil" in f.name:
            measure = "secap_infiltration"
        with rasterio.open(f) as r:
            cell_km2 = abs(r.res[0] * r.res[1]) / 1e6
            depth, _ = mask(r, naples.geometry, crop=True, nodata=np.nan)
        v = depth[0][np.isfinite(depth[0])]
        rows.append({"scenario": scenario, "measure": measure, "flooded_km2": v.size * cell_km2,
                     "flooded_15cm_km2": (v > 0.15).sum() * cell_km2, "flooded_30cm_km2": (v > 0.3).sum() * cell_km2,
                     "flooded_50cm_km2": (v > 0.5).sum() * cell_km2, "mean_depth_m": v.mean(),
                     "volume_million_m3": v.sum() * cell_km2})
    out = pd.DataFrame(rows).sort_values(["scenario", "measure"]).round(4)
    out.to_csv(OUT, index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
