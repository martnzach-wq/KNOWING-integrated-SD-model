"""Inputs of the optional heat-health submodel for South Westphalia (data/heat_health_swf/).

Exposure-response: Winklmayr et al. (2022), region Central (NRW), 2012-2021, digitised from eSupplement Figure 7.
The log-RR of the current and the previous week are added (constant weekly temperature); lags 2 and 3 are omitted,
as the paper finds them insignificant or slightly negative. The heat side starts at the threshold of eSupplement
Table 2 (minimum of the previous-week curve): logRR(T) = max(0, S(T) - S(threshold)), non-decreasing above it.
The 75+ curve mixes the 75-84 and 85+ curves in log-RR with the 85+ share of the 75+ deaths. [L], mix weight [A]

Population and deaths: sum of the five districts (IT.NRW Kommunalprofile). 65+ split into 65-74 and 75+ with the NRW
share of 31.12.2024, carried forward with the NRW projection of the 80+ share of the 65+. [D]/[A]
Death rates: 65-74 from the NRW age- and sex-specific rates 2025; 0-64 from the same rates on the district age bands;
75+ so that the three groups sum to the observed deaths of 2024. [D]/[L]
No microclimate: one land-cover class, zero coefficients (the urban-form levers have no effect). [A]

Climate driver (--isimip-raw <dir of point series written by `python -m knowing_dash.climate fetch`): per GCM x SSP
and year the mean over the 21 years around the year of heat days (tasmax >= 30), tropical nights (tasmin >= 20),
summer (JJA) means and the histogram of ISO-week mean temperatures (weekly mean of tas, 0.5 K bins).

Temperature offset (printed with --isimip-raw, set as climate_shift_k in city_config.py): DWD area mean of NRW minus
the grid cell, June-August 1991-2014, mean over the five GCMs (historical runs, bias-adjusted to W5E5). [D]

Run: python scripts/build_swf_heat_health.py [--isimip-raw <dir>]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "heat_health_swf"
SRC = OUT / "sources"

AGES_DLNM = ["<65", "65-74", "75-84", "85+"]
THRESHOLD = {"<65": 21.3, "65-74": 20.5, "75-84": 20.8, "85+": 20.2}  # eSupplement Table 2, Central 2012-2021 [L]
SHARE_85P_OF_75P_DEATHS = 0.55  # [A] NRW rates 2025 on an assumed 85+ share of 45 % of the 80+
LAGS = ("lag0", "lag1")
T_GRID = np.round(np.arange(10.0, 26.51, 0.1), 1)
FIT_RANGE = (8.0, 26.5)
YEARS = range(2024, 2051)
WEEK_BINS = np.arange(10.0, 36.01, 0.5)
GCMS = ("gfdl-esm4", "ipsl-cm6a-lr", "mpi-esm1-2-hr", "mri-esm2-0", "ukesm1-0-ll")
SSPS = ("ssp126", "ssp370", "ssp585")


def smooth_log_rr(T: list, rr: list, deg: int = 4) -> np.ndarray:
    """Polynomial in T fitted to the digitised log-RR points, on T_GRID."""
    t = np.array([a for a, b in zip(T, rr) if b is not None and FIT_RANGE[0] <= a <= FIT_RANGE[1]])
    y = np.log([b for a, b in zip(T, rr) if b is not None and FIT_RANGE[0] <= a <= FIT_RANGE[1]])
    return np.polyval(np.polyfit(t, y, deg), T_GRID)


def heat_curves() -> pd.DataFrame:
    dig = json.loads((SRC / "winklmayr2022_central_digitised.json").read_text())
    curves = {}
    for a in AGES_DLNM:
        s = sum(smooth_log_rr(dig["T"], dig["rr"][f"{lag}|{a}"]) for lag in LAGS)
        s0 = float(np.interp(THRESHOLD[a], T_GRID, s))
        curves[a] = np.maximum.accumulate(np.where(T_GRID > THRESHOLD[a], np.maximum(s - s0, 0.0), 0.0))
    w = SHARE_85P_OF_75P_DEATHS
    out = {"w0": curves["<65"], "w6574": curves["65-74"], "w75": (1 - w) * curves["75-84"] + w * curves["85+"]}
    return pd.concat([pd.DataFrame({"age": k, "T": T_GRID, "logRR": np.round(v, 6)}) for k, v in out.items()])


def population_and_rates() -> tuple[pd.DataFrame, pd.DataFrame]:
    prof = pd.read_csv(SRC / "swf_district_profiles.csv", dtype={"ags": str})
    tot = prof.groupby(["item", "year"]).value.sum()
    nrw = pd.read_csv(SRC / "nrw_population_age.csv").set_index(["year", "kind", "group"]).value
    s75_2024 = nrw[2024, "stock_total", "75+"] / (nrw[2024, "stock_total", "65-75"] + nrw[2024, "stock_total", "75+"])
    r80 = {y: nrw[y, "projection_total", "80+"] / (nrw[y, "projection_total", "65-80"] + nrw[y, "projection_total", "80+"])
           for y in (2024, 2035, 2050)}
    rows = []
    for y in YEARS:
        total = np.interp(y, [2024, 2035, 2050], [tot["proj_population_total", k] for k in (2024, 2035, 2050)])
        p65 = np.interp(y, [2024, 2035, 2050], [tot["proj_pop_65p", k] for k in (2024, 2035, 2050)])
        s75 = s75_2024 * np.interp(y, [2024, 2035, 2050], [r80[k] for k in (2024, 2035, 2050)]) / r80[2024]
        rows.append({"year": y, "0-64": round(total - p65), "65-74": round(p65 * (1 - s75)), "75+": round(p65 * s75)})
    pop = pd.DataFrame(rows).set_index("year")

    rates = pd.read_csv(SRC / "nrw_death_rates_2025.csv")
    rates["rate"] = (rates.male_per_1000 + rates.female_per_1000) / 2 / 1000  # sexes about equal below 65 [A]
    bands = {"pop_0_6": (0, 6), "pop_6_18": (6, 18), "pop_18_25": (18, 25), "pop_25_30": (25, 30),
             "pop_30_40": (30, 40), "pop_40_50": (40, 50), "pop_50_60": (50, 60), "pop_60_65": (60, 65)}

    def band_rate(a: int, b: int) -> float:  # rate of an age band, 5-year rates weighted by overlap
        w = np.clip(np.minimum(rates.age_to, b) - np.maximum(rates.age_from, a), 0, None)
        return float((w * rates.rate).sum() / w.sum())

    d064 = sum(tot[k, 2024] * band_rate(*ab) for k, ab in bands.items())
    m, f = nrw[2024, "stock_male", "65-75"], nrw[2024, "stock_female", "65-75"]
    sub = rates[(rates.age_from >= 65) & (rates.age_to <= 75)]
    r6574 = float((m * sub.male_per_1000.mean() + f * sub.female_per_1000.mean()) / (m + f) / 1000)
    p = pop.loc[2024]
    r75 = (tot["deaths", 2024] - d064 - p["65-74"] * r6574) / p["75+"]
    rate = pd.DataFrame({"rate_per_person": [d064 / p["0-64"], r6574, r75]},
                        index=pd.Index(["0-64", "65-74", "75+"], name="ag"))
    return pop, rate


def climate_driver(raw: Path, half_window: int = 10) -> pd.DataFrame:
    def series(gcm: str, scen: str, var: str) -> pd.Series:
        d = pd.read_csv(raw / f"{gcm}_{scen}_{var}.csv")
        t = next(c for c in d.columns if c.lower() in ("time", "date"))
        v = next(c for c in d.columns if c != t)
        s = pd.Series(d[v].to_numpy(float) - 273.15, index=pd.to_datetime(d[t]).dt.normalize())
        return s[~s.index.duplicated()]

    rows = []
    for gcm in GCMS:
        hist = {v: series(gcm, "historical", v) for v in ("tas", "tasmax", "tasmin")}
        for ssp in SSPS:
            day = pd.DataFrame({v: pd.concat([hist[v], series(gcm, ssp, v)]) for v in hist}).sort_index()
            day = day[~day.index.duplicated()]
            iso = day.index.isocalendar()
            week = day.tas.groupby([iso.year.values, iso.week.values]).mean()
            jja = day[day.index.month.isin([6, 7, 8])]
            for y in YEARS:
                lo, hi = y - half_window, y + half_window
                n = hi - lo + 1
                dw = day[(day.index.year >= lo) & (day.index.year <= hi)]
                wk = week[(week.index.get_level_values(0) >= lo) & (week.index.get_level_values(0) <= hi)]
                hist_w, _ = np.histogram(wk.to_numpy(), bins=WEEK_BINS)
                jw = jja[(jja.index.year >= lo) & (jja.index.year <= hi)]
                rows.append({"gcm": gcm, "ssp": ssp, "year": y,
                             "heat_days": float((dw.tasmax >= 30).sum() / n),
                             "tropical_nights": float((dw.tasmin >= 20).sum() / n),
                             "jja_tmax_mean": float(jw.tasmax.mean()), "jja_tmin_mean": float(jw.tasmin.mean()),
                             **{f"wk_{b:.1f}": c / n for b, c in zip(WEEK_BINS[:-1], hist_w)}})
    return pd.DataFrame(rows).round(4)


def climate_shift(raw: Path, period: tuple[int, int] = (1991, 2014)) -> float:
    """Summer (JJA) mean of the DWD NRW area mean minus that of the grid cell, K."""
    nrw = pd.read_csv(SRC / "dwd_nrw_summer_tm.csv").groupby("year").tm_nrw.mean().loc[period[0]:period[1]].mean()
    cell = []
    for gcm in GCMS:
        d = pd.read_csv(raw / f"{gcm}_historical_tas.csv")
        s = pd.Series(d.tas.to_numpy(float) - 273.15, index=pd.to_datetime(d.time))
        s = s[s.index.month.isin([6, 7, 8]) & (s.index.year >= period[0]) & (s.index.year <= period[1])]
        cell.append(s.groupby(s.index.year).mean().mean())
    return float(nrw - np.mean(cell))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--isimip-raw", type=Path, default=None)
    args = ap.parse_args()
    heat_curves().to_csv(OUT / "rr.csv", index=False)
    pop, rate = population_and_rates()
    pop.to_csv(OUT / "population.csv")
    rate.to_csv(OUT / "rates.csv")
    pd.DataFrame({"isoweek": range(1, 54), **{c: 1 / 52.18 for c in ("sh0", "sh6574", "sh75")}}).round(6).to_csv(
        OUT / "week_profile.csv", index=False)  # flat week profile [A]
    pd.DataFrame({"area_km2": [1.0], "pct_area": [100.0], "sealed_pct": [0.0], "bldg_area_pct": [0.0],
                  "bldg_height": [0.0], "young_trees_raw": [0], "mature_trees_raw": [0], "pop_all": [1.0]},
                 index=pd.Index(["region"], name="cls")).to_csv(OUT / "class_state.csv")
    zero = {f: 0.0 for f in ("sealed", "height", "canopy")}
    (OUT / "lambda.json").write_text(json.dumps({"posterior_mean": {"tmax": zero, "tmin": zero}}, indent=1) + "\n")
    if args.isimip_raw is not None:
        climate_driver(args.isimip_raw).to_csv(OUT / "climate_driver.csv", index=False)
        print(f"climate_shift_k: {climate_shift(args.isimip_raw):.2f} K")
    print(rate, pop.loc[[2024, 2035, 2050]], sep="\n")


if __name__ == "__main__":
    main()
