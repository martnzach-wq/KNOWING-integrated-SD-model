"""
transfer_band_analysis.py

Re-analysis of the Granollers transfer band (paper Task D, author comment on Figure 5b). Granollers has no ABM light
runs; its single-measure effects are transferred from Tallinn, Naples and South Westphalia (regsim D55, D56) and
carry the measure-specific transfer band of D69, whose two ends set all five transport measures to the same end.

    D1  cross-test ratios ABM light / transferred effect (2040, % change of car trips), single-donor and
        similarity-weighted leave-one-out (the Granollers rule), with their quantiles
    D2  band variants: (a) independent ratios per measure, (b) one common ratio, (c) ratios of the Tallinn-Naples
        pairs only, (d) centre at the median ratio; and the D69 ends
    D3  decomposition: one measure at a time at its D69 end

The lever factor of a measure depends only on that measure's single-measure effect (the effects are runs with one
lever each), so each factor is read from a grid of single-measure effects over the factor (log-linear
interpolation) instead of one refit per draw; `check_interpolation` compares this with full refits
(knowing_dash.response.fit_factors is the same least-squares fit as regsim recalibrate_joint with effect targets
only).

Writes data/transfer_band_granollers/cross_test_ratios.csv, band_variants.csv, band_draws.csv, band_decomposition.csv,
lever_effect_grid.csv and the tables of docs/transfer_band.md. Needs regsim (CollaborativeFilteringFramework) on the
path.

    python scripts/transfer_band_analysis.py [--doc-only]

--doc-only rewrites docs/transfer_band.md from the CSV files of the last run (the full run takes about 15 minutes,
most of it the three refits of the interpolation check).
"""

from __future__ import annotations

import copy
import dataclasses
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from run_model import ROOT, get_city, run  # noqa: E402  (puts the model directory on sys.path)

from regsim.causal import sd_knowing as K  # noqa: E402

DATA = ROOT / "data" / "transfer_band_granollers"
DOC = ROOT / "docs" / "transfer_band.md"
YEAR = 2040
DONOR_FILES = {"TALLINN": "abm_light_tallinn.csv", "NAPLES": "abm_light_naples.csv",
               "SOUTH_WESTPHALIA": "abm_light_swf.csv"}
SEED = 20261216
N_DRAWS = 1000
QUANTILES = (0.1, 0.5, 0.9)
REPORT_YEARS = (2030, 2040, 2050)
PKM_METHOD = "centroid"
FACTOR_GRID = np.exp(np.linspace(np.log(0.01), np.log(100.0), 41))  # bounds of the joint fit (0.01, 100)


# --- D1 ----------------------------------------------------------------------------------------------------------
def abm_effects() -> dict[str, pd.Series]:
    """ABM light single-measure effects 2040 (% change of car trips) of the three demonstrators."""
    abm = ROOT / "abm_base_year"
    return {c: K.abm_light_targets(abm / f)[1].xs(YEAR, level=1) for c, f in DONOR_FILES.items()}


def cross_test(model, eff: dict[str, pd.Series]) -> pd.DataFrame:
    """Ratios ABM light / transferred effect: every target from each other city alone ("single donor") and from
    the other two similarity-weighted ("weighted, leave-one-out", the rule of the Granollers transfer with
    lever-specific features, regsim `transfer_effects_weighted`)."""
    rows = []
    for t in eff:
        for d in eff:
            if d == t:
                continue
            tr = K.transfer_effects(model, t, {d: eff[d]}, YEAR)[0]
            rows += [("single donor", t, d, ms, v, tr.get(ms, np.nan)) for ms, v in eff[t].items()]
        donors = {d: eff[d] for d in eff if d != t}
        w = K.transfer_effects_weighted(model, t, donors, YEAR, lever_features=K.LEVER_FEATURES)["effects"]
        rows += [("weighted, leave-one-out", t, "+".join(donors), ms, v, w.get(ms, np.nan)) for ms, v in eff[t].items()]
    df = pd.DataFrame(rows, columns=["rule", "target", "donors", "measure", "abm_light_effect", "transferred_effect"])
    df = df[np.isfinite(df.transferred_effect) & (df.transferred_effect != 0)].copy()
    df["ratio"] = df.abm_light_effect / df.transferred_effect
    return df.reset_index(drop=True)


def ratio_pools(ct: pd.DataFrame) -> dict[str, np.ndarray]:
    """Empirical ratio pools of the variants: all weighted leave-one-out ratios (the D56 pool) and the
    Tallinn-Naples pairs only (with two cities the leave-one-out rule is the single-donor transfer)."""
    w = ct[ct.rule == "weighted, leave-one-out"]
    tn = ct[(ct.rule == "single donor") & ct.target.isin(["TALLINN", "NAPLES"]) & ct.donors.isin(["TALLINN", "NAPLES"])]
    return {"all pairs": w.ratio.to_numpy(), "Tallinn-Naples": tn.ratio.to_numpy()}


def pool_quantiles(ct: pd.DataFrame, pools: dict[str, np.ndarray]) -> pd.DataFrame:
    rows = [{"pool": f"{rule} ({len(g)} ratios)", **dict(zip(("q10", "q50", "q90"), np.quantile(g.ratio, QUANTILES)))}
            for rule, g in ct.groupby("rule", sort=False)]
    tn = pools["Tallinn-Naples"]
    rows.append({"pool": f"Tallinn-Naples pairs ({len(tn)} ratios)",
                 **dict(zip(("q10", "q50", "q90"), np.quantile(tn, QUANTILES)))})
    return pd.DataFrame(rows)


# --- lever factor from a single-measure effect ------------------------------------------------------------------
def granollers(cal: dict | None = None):
    g = get_city("granollers")
    if cal is None:
        return g
    m = copy.copy(g.mobility)
    m.lever_calibration = {**m.lever_calibration, **cal}
    return dataclasses.replace(g, mobility=m)


def effect_grid(model, measures: list[str]) -> pd.DataFrame:
    """Single-measure effect of Granollers 2040 (% change of car trips) over the factor grid of each lever."""
    base = model.city("GRANOLLERS")
    cal = dict(base.mobility.lever_calibration)
    rows = []
    for ms in measures:
        lever, key = K.MEASURE_LEVERS[ms]
        for f in FACTOR_GRID:
            e = 100 * K.single_measure_effect(model, "GRANOLLERS", lever, {**cal, key: float(f)}, YEAR)
            rows.append(dict(measure=ms, lever=key, factor=float(f), effect=e))
    return pd.DataFrame(rows)


def factors_for(grid: pd.DataFrame, effects: dict[str, float]) -> tuple[dict[str, float], list[str]]:
    """Lever factors whose single-measure effects equal ``effects`` (log-linear interpolation on the grid; an
    effect beyond the grid takes the bound) and the measures clipped at a bound."""
    out, clipped = {}, []
    for ms, e in effects.items():
        g = grid[grid.measure == ms].sort_values("effect")  # effects are negative and fall with the factor
        x, y = g.effect.to_numpy(), np.log(g.factor.to_numpy())
        if e < x[0] or e > x[-1]:
            clipped.append(ms)
        out[g.lever.iloc[0]] = float(np.exp(np.interp(e, x, y)))
    return out, clipped


# --- outcomes --------------------------------------------------------------------------------------------------
PATH_COLUMNS = ("car_driver_pct", "car_driver_and_passenger_pct", "total", "transport")


def paths(cal: dict | None, pi: float) -> pd.DataFrame:
    """Yearly car-driver and car pkm share (%) and total and transport emissions (kt CO2) of Granollers."""
    fr = run(granollers(cal), pi, PKM_METHOD)
    m, es = fr["mobility"], fr["energy_supply"]
    drv = 100 * m[f"{PKM_METHOD}.modal_split.car"]
    return pd.DataFrame({"car_driver_pct": drv,
                         "car_driver_and_passenger_pct": drv + 100 * m[f"{PKM_METHOD}.modal_split.car passenger"],
                         "total": es["total_emissions_kt"], "transport": es["em_transport"]}).loc[2019:2050]


def outcomes(p: pd.DataFrame) -> dict[str, float]:
    out = {}
    for y in REPORT_YEARS:
        out[f"car_driver_pct_{y}"] = float(p.loc[y, "car_driver_pct"])
        out[f"emissions_kt_{y}"] = float(p.loc[y, "total"])
    return out


def draws(grid, central: pd.Series, pool: np.ndarray, rng, common: bool) -> tuple[pd.DataFrame, np.ndarray]:
    """``N_DRAWS`` draws of the ratios; the outcomes per draw and the paths (draw x year x PATH_COLUMNS)."""
    rows, stack = [], []
    for i in range(N_DRAWS):
        r = rng.choice(pool, size=1 if common else len(central), replace=True)
        r = np.repeat(r, len(central)) if common else r
        eff = dict(zip(central.index, central.to_numpy() * r, strict=True))
        cal, clipped = factors_for(grid, eff)
        p = paths(cal, 1.0)
        stack.append(p[list(PATH_COLUMNS)].to_numpy())
        rows.append({"draw": i, **{f"ratio {ms}": float(x) for ms, x in zip(central.index, r, strict=True)},
                     "clipped": ", ".join(clipped), **outcomes(p)})
    return pd.DataFrame(rows), np.stack(stack)


def path_quantiles(variant: str, stack: np.ndarray, years, bau: pd.DataFrame) -> pd.DataFrame:
    """Pointwise 10/50/90 % quantiles of the paths at PI = 1, and the BAU (PI = 0) path, which does not depend on
    the lever factors."""
    qs = np.quantile(stack, QUANTILES, axis=0)
    rows = [pd.DataFrame(qs[k], columns=list(PATH_COLUMNS)).assign(variant=variant, pi=1.0, year=list(years),
                                                                    quantile=q)
            for k, q in enumerate(QUANTILES)]
    rows += [bau.reset_index(drop=True)[list(PATH_COLUMNS)].assign(variant=variant, pi=0.0, year=list(years),
                                                                   quantile=q) for q in QUANTILES]
    return pd.concat(rows, ignore_index=True)[["variant", "pi", "quantile", "year", *PATH_COLUMNS]]


def quantile_rows(variant: str, assumption: str, d: pd.DataFrame, bau: dict) -> list[dict]:
    rows = []
    for y in REPORT_YEARS:
        for q, name in (("car_driver_pct", "car-driver pkm share (%)"), ("emissions_kt", "total emissions (kt CO2)")):
            col = f"{q}_{y}"
            qs = np.quantile(d[col], QUANTILES) if len(d) > 1 else np.repeat(d[col].iloc[0], 3)
            rows.append(dict(variant=variant, assumption=assumption, quantity=name, year=y, pi=1.0,
                             q10=qs[0], q50=qs[1], q90=qs[2]))
            rows.append(dict(variant=variant, assumption=assumption, quantity=name, year=y, pi=0.0,
                             q10=bau[col], q50=bau[col], q90=bau[col]))
    return rows


def check_interpolation(model, grid, central: pd.Series, pool, rng, n: int = 3) -> pd.DataFrame:
    """Interpolated factors against full refits (knowing_dash.response.fit_factors) at ``n`` independent draws."""
    from knowing_dash.response import fit_factors

    rows = []
    for i in range(n):
        r = rng.choice(pool, size=len(central), replace=True)
        eff = central * r
        interp, _ = factors_for(grid, eff.to_dict())
        full = fit_factors(model, "GRANOLLERS", eff)
        a, b = outcomes(paths(interp, 1.0)), outcomes(paths(full, 1.0))
        rows.append(dict(check=str(i + 1), **{f"factor {k} interp / refit": interp[k] / full[k] for k in interp},
                         car_driver_pct_2050_interp=a["car_driver_pct_2050"],
                         car_driver_pct_2050_refit=b["car_driver_pct_2050"],
                         emissions_kt_2050_interp=a["emissions_kt_2050"], emissions_kt_2050_refit=b["emissions_kt_2050"]))
    return pd.DataFrame(rows)


def between_target_share(ct: pd.DataFrame) -> float:
    """Share of the variance of the log weighted leave-one-out ratios that lies between the target cities: near 1
    if a city's measures err together (one common factor), near 0 if each measure errs on its own."""
    w = ct[ct.rule == "weighted, leave-one-out"]
    lr = np.log(w.ratio)
    m = lr.groupby(w.target).transform("mean")
    return float(((m - lr.mean()) ** 2).sum() / ((lr - lr.mean()) ** 2).sum())


def lever_reach(grid: pd.DataFrame, central: pd.Series) -> pd.DataFrame:
    """Strongest single-measure effect each lever reaches within the factor bounds, and the ratio at which a
    transferred effect reaches it."""
    reach = grid.groupby("measure").effect.min()
    return pd.DataFrame({"central_effect": central, "strongest_effect": reach.reindex(central.index),
                         "ratio_at_bound": reach.reindex(central.index) / central}).reset_index(names="measure")


def regsim_commit() -> str:
    path = Path(K.__file__).resolve().parents[3]
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def main() -> int:
    model = K.load(str(ROOT))
    band = json.loads((DATA / "response_band.json").read_text())
    central = pd.Series(band["effects"])
    measures = list(central.index)

    # D1
    eff = abm_effects()
    ct = cross_test(model, eff)
    ct.to_csv(DATA / "cross_test_ratios.csv", index=False, float_format="%.6g")
    pools = ratio_pools(ct)
    pool_q = pool_quantiles(ct, pools)

    # lever factors from the grid of single-measure effects
    grid = effect_grid(model, measures)
    grid.to_csv(DATA / "lever_effect_grid.csv", index=False, float_format="%.6g")
    rng = np.random.default_rng(SEED)
    check = check_interpolation(model, grid, central, pools["all pairs"], rng)
    check.to_csv(DATA / "interpolation_check.csv", index=False, float_format="%.6g")

    bau_p = paths(None, 0.0)
    years = list(bau_p.index)
    bau, cur = outcomes(bau_p), outcomes(paths(None, 1.0))
    rows = quantile_rows("current configuration", "central transferred effects", pd.DataFrame([cur]), bau)
    for end in ("weak", "strong"):
        rows += quantile_rows(f"D69 {end} end", "all five measures at the same end of their D69 band",
                              pd.DataFrame([outcomes(paths(band[f"cal_{end}"], 1.0))]), bau)
    variants = {
        "(a) independent": ("one ratio per measure, drawn independently from the 23 weighted leave-one-out ratios",
                            pools["all pairs"], False),
        "(b) common factor": ("one ratio per draw for all measures, from the same 23 ratios", pools["all pairs"], True),
        "(c) Tallinn-Naples pairs": ("as (a), ratios of the Tallinn-Naples pairs only", pools["Tallinn-Naples"],
                                     False),
    }
    all_draws, band_paths = [], []
    for name, (assumption, pool, common) in variants.items():
        d, stack = draws(grid, central, pool, rng, common)
        all_draws.append(d.assign(variant=name))
        band_paths.append(path_quantiles(name, stack, years, bau_p))
        rows += quantile_rows(name, assumption, d, bau)
    median = float(np.median(pools["all pairs"]))
    cal_d, _ = factors_for(grid, (central * median).to_dict())
    p_d = paths(cal_d, 1.0)
    band_paths.append(path_quantiles("(d) centre at the median ratio", p_d[list(PATH_COLUMNS)].to_numpy()[None],
                                     years, bau_p))
    rows += quantile_rows("(d) centre at the median ratio", f"central effects x {median:.2f} (report only)",
                          pd.DataFrame([outcomes(p_d)]), bau)
    table = pd.DataFrame(rows)
    table.to_csv(DATA / "band_variants.csv", index=False, float_format="%.6g")
    pd.concat(band_paths, ignore_index=True).to_csv(DATA / "band_paths.csv", index=False, float_format="%.6g")
    draws_all = pd.concat(all_draws, ignore_index=True)
    draws_all.to_csv(DATA / "band_draws.csv", index=False, float_format="%.6g")

    # D3: one measure at its D69 end, the others central
    dec = []
    for ms in measures:
        for end in ("weak", "strong"):
            eff_m = central.copy()
            eff_m[ms] = band[end][ms]
            cal_m, _ = factors_for(grid, eff_m.to_dict())
            o = outcomes(paths(cal_m, 1.0))
            dec.append(dict(measure=ms, end=end, effect_2040=band[end][ms], central_effect_2040=central[ms],
                            car_driver_pct_2050=o["car_driver_pct_2050"], emissions_kt_2050=o["emissions_kt_2050"]))
    dec = pd.DataFrame(dec)
    dec.to_csv(DATA / "band_decomposition.csv", index=False, float_format="%.6g")

    write_doc(ct, pool_q, table, dec, check, draws_all, cur, median, grid, central)
    print(pool_q.round(3).to_string(index=False))
    print(table[(table.year == 2050) & (table.pi == 1.0)].round(2).to_string(index=False))
    return 0


def _md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(lines)


def write_doc(ct, pool_q, table, dec, check, draws_all, cur, median, grid, central) -> None:
    t50 = table[(table.year == 2050) & (table.pi == 1.0)]
    wide = t50.pivot_table(index=["variant", "assumption"], columns="quantity", values=["q10", "q50", "q90"],
                           sort=False)
    out = []
    for (v, a), r in wide.iterrows():
        c, e = "car-driver pkm share (%)", "total emissions (kt CO2)"
        out.append(dict(variant=v, assumption=a,
                        car_share_q10_q50_q90=f"{r[('q10', c)]:.1f} / {r[('q50', c)]:.1f} / {r[('q90', c)]:.1f}",
                        emissions_q10_q50_q90=f"{r[('q10', e)]:.1f} / {r[('q50', e)]:.1f} / {r[('q90', e)]:.1f}"))
    variants_md = _md(pd.DataFrame(out))
    by_measure = (ct[ct.rule == "weighted, leave-one-out"].groupby("measure").ratio
                  .agg(["count", "min", "median", "max"]).reset_index())
    dec_w = dec.pivot_table(index="measure", columns="end", values=["car_driver_pct_2050", "emissions_kt_2050"])
    dec_rows = []
    for ms, r in dec_w.iterrows():
        dec_rows.append(dict(measure=ms,
                             car_share_weak_strong=f"{r[('car_driver_pct_2050', 'weak')]:.1f} / "
                                                   f"{r[('car_driver_pct_2050', 'strong')]:.1f}",
                             width_pp=r[("car_driver_pct_2050", "weak")] - r[("car_driver_pct_2050", "strong")],
                             emissions_weak_strong=f"{r[('emissions_kt_2050', 'weak')]:.1f} / "
                                                   f"{r[('emissions_kt_2050', 'strong')]:.1f}"))
    dec_md = _md(pd.DataFrame(dec_rows).sort_values("width_pp", ascending=False))
    clip = draws_all.assign(c=draws_all.clipped.fillna("").astype(str).str.len() > 0).groupby("variant").c.mean()
    clipped_by = sorted({m for v in draws_all.clipped.dropna().astype(str) for m in v.split(", ") if m})
    reach = lever_reach(grid, central)
    bau_t = table[(table.pi == 0) & (table.year == 2050)].groupby("quantity").q50.first()
    s = f"""# Transfer band of Granollers

Generated by `scripts/transfer_band_analysis.py` (regsim commit `{regsim_commit()}`, seed {SEED}, {N_DRAWS} draws per
variant). Paper Task D: the transfer band of Figure 5b. Effects are single-measure effects in 2040 as % change of car
trips (the unit of ABM light and of `response_band.json`); outcomes are the car-driver pkm share and the total
emissions of Granollers. The central configuration `city_config.GRANOLLERS` is not changed.

## Cross-test ratios (D1)

`data/transfer_band_granollers/cross_test_ratios.csv`: ABM light effect / transferred effect of each measure of
Tallinn, Naples and South Westphalia, from each other city alone (single donor) and from the other two cities
similarity-weighted, the target left out (the rule of the Granollers transfer, with lever-specific features). The
pooled band of D56 (0.27-3.47, median 0.61, 23 effects) comes from the weighted leave-one-out ratios; D69 scales it
per measure with the spread of the single-donor ratios.

{_md(pool_q)}

Weighted leave-one-out ratios by measure:

{_md(by_measure)}

{between_target_share(ct):.0%} of the variance of the log weighted leave-one-out ratios lies between the three target
cities, the rest between the measures of a city: the transfer errors of the measures of one city are largely
independent, not one common factor.

## Band variants (D2), 2050, pathway (PI = 1)

10 / 50 / 90 % quantiles. BAU (PI = 0) does not depend on the lever factors: car-driver share
{bau_t['car-driver pkm share (%)']:.1f} %, emissions {bau_t['total emissions (kt CO2)']:.1f} kt in 2050. The years
2030, 2040 and 2050 and both scenarios are in `band_variants.csv`, the draws in `band_draws.csv`, the pointwise
quantiles of every year in `band_paths.csv`.

{variants_md}

Strongest single-measure effect each lever reaches within the factor bounds (0.01-100), and the ratio at which the
transferred effect reaches it:

{_md(reach)}

A drawn effect beyond this reach takes the bound ({', '.join(clipped_by) or 'no measure'}): {', '.join(f'{k} {v:.1%}'
for k, v in clip.items())} of the draws.

Interpolated lever factors against full refits at three draws (`fit_factors`):

{_md(check.round(4))}

Largest difference of the 2050 outcomes between interpolation and refit:
{(check.car_driver_pct_2050_interp - check.car_driver_pct_2050_refit).abs().max():.2f} pp car-driver share,
{(check.emissions_kt_2050_interp - check.emissions_kt_2050_refit).abs().max():.2f} kt emissions. A factor ratio far
from 1 lies on the flat part of a lever's grid (cycling saturates, table above), where the factor does not change
the effect.

## Decomposition (D3), 2050, PI = 1

One measure at its D69 end, the others at their central effects (current configuration:
{cur['car_driver_pct_2050']:.1f} %, {cur['emissions_kt_2050']:.1f} kt):

{dec_md}
"""
    DOC.write_text(s, encoding="utf-8")


def doc_only() -> int:
    """Rewrite docs/transfer_band.md from the CSV files of the last full run."""
    central = pd.Series(json.loads((DATA / "response_band.json").read_text())["effects"])
    ct = pd.read_csv(DATA / "cross_test_ratios.csv")
    pools = ratio_pools(ct)
    table = pd.read_csv(DATA / "band_variants.csv")
    c = table[(table.variant == "current configuration") & (table.pi == 1.0) & (table.year == 2050)]
    cur = {"car_driver_pct_2050": float(c[c.quantity.str.startswith("car")].q50.iloc[0]),
           "emissions_kt_2050": float(c[c.quantity.str.startswith("total")].q50.iloc[0])}
    write_doc(ct, pool_quantiles(ct, pools), table, pd.read_csv(DATA / "band_decomposition.csv"),
              pd.read_csv(DATA / "interpolation_check.csv", dtype={"check": str}), pd.read_csv(DATA / "band_draws.csv"),
              cur, float(np.median(pools["all pairs"])), pd.read_csv(DATA / "lever_effect_grid.csv"), central)
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(doc_only() if "--doc-only" in sys.argv[1:] else main())
