"""
run_model.py

Runs the integrated model for one demonstrator and one policy intensity:
microclimate -> mobility -> energy demand -> energy supply, 2019-2050, annual step.
Writes one CSV per sub-model (rows = years, columns = variables) to the output directory:

    microclimate.csv   cooling degree days and hot-day temperatures (where calibrated)
    mobility.csv       EV fleet share, distances per resident and modal split (both pkm methods)
    energy_demand.csv  final energy per sector and carrier (GWh)
    energy_supply.csv  supply, imports and emissions (GWh, kt CO2)
    land_use.csv       carbon sink of land use (kt CO2 per year, positive = removal), where a city has it

Usage:
    python scripts/run_model.py --city tallinn --pi 1 --out outputs/tallinn_pi1
    python scripts/run_model.py --city granollers --pi 0 --out outputs/granollers_bau --pkm-method mode_specific
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import city_config  # noqa: E402
from energy_demand import run_energy_demand  # noqa: E402
from energy_supply import run_energy_supply  # noqa: E402
from flooding import run_flooding  # noqa: E402
from landuse import run_landuse  # noqa: E402
from mobility import run_mobility  # noqa: E402

CITIES = {
    "tallinn": "TALLINN",
    "granollers": "GRANOLLERS",
    "naples": "NAPLES",
    "south_westphalia": "SOUTH_WESTPHALIA",
}
SUBMODELS = ("microclimate", "mobility", "energy_demand", "energy_supply")
PKM_METHODS = ("centroid", "mode_specific")


def get_city(name: str) -> city_config.CityConfig:
    """CityConfig of a demonstrator by its command-line name (tallinn, granollers, naples, south_westphalia)."""
    try:
        return getattr(city_config, CITIES[name])
    except KeyError:
        raise ValueError(f"unknown city {name!r}; choose from {sorted(CITIES)}") from None


def _frame(years: np.ndarray, series: dict) -> pd.DataFrame:
    """Keep the annual series of a result dict (1-D arrays of the length of ``years``)."""
    n = len(years)
    cols = {}
    for key, value in series.items():
        if key in ("years", "pi"):
            continue
        arr = np.asarray(value) if not isinstance(value, dict) else None
        if arr is not None and arr.ndim == 1 and arr.shape[0] == n and np.issubdtype(arr.dtype, np.number):
            cols[key] = arr.astype(float)
    df = pd.DataFrame(cols, index=pd.Index(years.astype(int), name="year"))
    return df


def _mobility_frame(mob: dict) -> pd.DataFrame:
    years = mob["years"]
    df = _frame(years, {"ev_share_pct": mob["ev_share"]})
    for method in PKM_METHODS:
        if method not in mob:
            continue
        r = mob[method]
        flat = {f"{method}.{k}": v for k, v in r.items() if k != "modal_split"}
        flat.update({f"{method}.modal_split.{mode}": v for mode, v in r["modal_split"].items()})
        df = df.join(_frame(years, flat))
    return df


def _microclimate_frame(mc: dict) -> pd.DataFrame:
    years = mc["years"]
    df = _frame(years, mc)
    if "intensity" in mc:  # lever intensity per urban feature [feature, year]
        from microclimate import FEATURES

        df = df.join(_frame(years, {f"intensity.{f}": mc["intensity"][i] for i, f in enumerate(FEATURES)}))
    return df


def run(city: str | city_config.CityConfig, pi: float, pkm_method: str = "centroid") -> dict[str, pd.DataFrame]:
    """Run the integrated model and return one DataFrame per sub-model (index = year)."""
    cfg = get_city(city) if isinstance(city, str) else city
    mob = run_mobility(cfg, pi_scenario=pi)
    ed = run_energy_demand(cfg, mob, pkm_method=pkm_method)
    es = run_energy_supply(cfg, ed)
    frames = {
        "microclimate": _microclimate_frame(mob["microclimate"]),
        "mobility": _mobility_frame(mob),
        "energy_demand": _frame(ed["years"], ed),
        "energy_supply": _frame(es["years"], es),
    }
    if getattr(cfg, "land_use", None) is not None:
        lu = run_landuse(cfg, pi, es, ed)
        frames["land_use"] = _frame(lu["years"], lu)
    if getattr(cfg, "flooding", None) is not None:
        frames["flooding"] = run_flooding(cfg, years=ed["years"], pi=pi)
    return frames


def write(frames: dict[str, pd.DataFrame], out: str | Path) -> list[Path]:
    """Write the sub-model frames as CSV (full float precision) to ``out``."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in frames:
        path = out / f"{name}.csv"
        frames[name].to_csv(path, float_format="%.17g")
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[1], formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--city", required=True, choices=sorted(CITIES))
    p.add_argument("--pi", type=float, required=True, help="policy intensity: 0 = BAU, 1 = full pathway")
    p.add_argument("--out", required=True, help="output directory (created if missing)")
    p.add_argument("--pkm-method", default="centroid", choices=PKM_METHODS,
                   help="trip lengths for transport energy: centroid (default; ABM light trip lengths where given, "
                        "the calibration basis) or mode_specific (lengths derived from speeds)")
    a = p.parse_args(argv)
    frames = run(a.city, a.pi, a.pkm_method)
    for path in write(frames, a.out):
        print(path)
    e = frames["energy_supply"]["total_emissions_kt"]
    print(f"{a.city} PI={a.pi:g}: total emissions {e[2019]:.1f} / {e[2030]:.1f} / {e[2050]:.1f} kt (2019 / 2030 / 2050)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
