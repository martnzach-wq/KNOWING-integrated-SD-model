"""Build the Granollers flood-risk table from the Congost InfoWorks ICM runs of D3.4b (section 4.3.1).

Scenario codes (D3.4b Table 1): climate r = reanalysis 2000-2020, b = SSP1-2.6 2080s, a = SSP5-8.5 2080s;
configuration 1 = current land use and drainage, 2 = Conecta Congost Natura 2025; return period 10, 100, 500 years.
Configuration 3 of the files is not described in D3.4b and is not used.

Inputs (Zenodo):
  Damage.gpkg     (10.5281/zenodo.18232841), layer ParcelDamage_2026: direct damage per cadastral parcel, columns
                  E_<climate>_<conf>_<T> in EUR
  risk_veh.gpkg   (10.5281/zenodo.18233312), layers impact_veh_risk_<climate>_<conf>_<T>: 2D mesh elements with the
                  maximum depth DEPTH2D (m) and the element area AREA2D (m2); an element cut by census sections
                  appears once per part and is counted once

Output: data/flood_risk_granollers/risk_table.csv with one row per climate, configuration and return period:
damage (EUR), flooded area deeper than 0.10 m (km2) and flood volume (million m3) on the model domain.

Usage: python scripts/build_granollers_flood_risk.py --damage <Damage.gpkg> --hazard <risk_veh.gpkg>
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import pyogrio

CLIMATES = ("r", "b", "a")
CONFIGURATIONS = ("1", "2")
RETURN_PERIODS = (10, 100, 500)
DEPTH_MIN_M = 0.10
OUT = Path(__file__).resolve().parents[1] / "data" / "flood_risk_granollers" / "risk_table.csv"


def build(damage_gpkg: str, hazard_gpkg: str) -> pd.DataFrame:
    parcels = pyogrio.read_dataframe(damage_gpkg, layer="ParcelDamage_2026", read_geometry=False)
    rows = []
    for c in CLIMATES:
        for k in CONFIGURATIONS:
            for t in RETURN_PERIODS:
                code = f"{c}_{k}_{t:03d}"
                mesh = pyogrio.read_dataframe(hazard_gpkg, layer=f"impact_veh_risk_{code}", read_geometry=False,
                                              columns=["element_no", "DEPTH2D", "AREA2D"])
                mesh = mesh.drop_duplicates("element_no")
                depth = mesh.DEPTH2D.clip(lower=0.0)
                rows.append({
                    "climate": c, "configuration": k, "return_period": t,
                    "damage_eur": round(float(parcels[f"E_{code}"].fillna(0.0).sum()), 2),
                    "area_km2": round(float(mesh.AREA2D[depth >= DEPTH_MIN_M].sum()) / 1e6, 6),
                    "volume_million_m3": round(float((depth * mesh.AREA2D).sum()) / 1e6, 6),
                })
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--damage", required=True)
    ap.add_argument("--hazard", required=True)
    a = ap.parse_args()
    table = build(a.damage, a.hazard)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
