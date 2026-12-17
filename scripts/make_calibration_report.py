"""
make_calibration_report.py

Writes docs/calibration.md: provenance counts, targets, tolerances, achieved values, calibrated parameters and fit
metrics of every demonstrator. All numbers come from scripts/calibration_targets.py and
scripts/make_data_provenance.py; the report is never edited by hand.

Usage: python scripts/make_calibration_report.py
"""

from __future__ import annotations

import math

import pandas as pd

import calibration_targets as ct
import lever_identifiability as li
import make_data_provenance as dp
from run_model import ROOT, get_city

OUT = ct.ROOT / "docs" / "calibration.md"
NAMES = {"tallinn": "Tallinn", "granollers": "Granollers", "naples": "Naples", "south_westphalia": "South Westphalia"}



# short-run / long-run ratios of the partial adjustment model (a = SR / LR) reported in the literature
ADJ_SOURCES = [
    ("US transit, 198 agencies 1991-2012: fare elasticity -0.34 short run, -0.66 long run; 90 % of the adjustment "
     "within 18 to 36 months", -0.34 / -0.66, "Schimek 2015"),
    ("Canadian transit, 99 agencies 2002-2016: fare -0.24 / -1.1, service 0.28 / 1.3", -0.24 / -1.1, "Li et al. 2020"),
    ("Review of price elasticities: long run 1.5 to 3 times the short run", (1 / 3, 1 / 1.5), "Goodwin 1992"),
    ("Road traffic and fuel price: about a third of the long-run effect in the first year", 1 / 3,
     "Goodwin, Dargay and Hanly 2004"),
]

ADJ_REFERENCES = [
    "Cantillo, V., Ortúzar, J. de D. and Williams, H. C. W. L. (2007). Modeling discrete choices in the presence of "
    "inertia and serial correlation. *Transportation Science*.",
    "Goodwin, P. B. (1992). A review of new demand elasticities with special reference to short and long run "
    "effects of price changes. *Journal of Transport Economics and Policy* 26(2).",
    "Goodwin, P., Dargay, J. and Hanly, M. (2004). Elasticities of road traffic and fuel consumption with respect "
    "to price and income: a review. *Transport Reviews* 24(3).",
    "Guajardo Ortega, M. F. et al. (2024). Mode choice inertia and shock: three months of almost fare-free public "
    "transport in Germany. *Economics of Transportation*.",
    "La Paix Puello, L. et al. (2021). The influence of panel effects and inertia on travel cost elasticities for "
    "car use and public transport. *Transportation*.",
    "Li, L. et al. (2020). Empirical analysis of long-run elasticities and asymmetric effects of transit demand "
    "determinants. *Transportation Research Record*.",
    "Meaney, A. et al. (Oxera) (2005). How do rail passengers respond to change? European Transport Conference.",
    "Schimek, P. (2015). Dynamic estimates of fare elasticity for U.S. public transit. *Transportation Research "
    "Record*.",
    "Wardman, M. (2022). Meta-analysis of price elasticities of travel demand in Great Britain: update and "
    "extension. *Transportation Research Part A*.",
]


def years_to(a: float, share: float = 0.9) -> float:
    """Years until the given share of the long-run effect is reached under partial adjustment with rate a."""
    return math.inf if a <= 0 else (0.0 if a >= 1 else math.log(1 - share) / math.log(1 - a))


def adjustment_literature() -> str:
    a_cfg = 0.5
    rates = [x for _, a, _ in ADJ_SOURCES for x in (a if isinstance(a, tuple) else (a,))]
    rows = "\n".join(
        f"| {a:.2f} | {100 * a:.0f} % | {years_to(a):.1f} |" for a in (1.0, 0.7, a_cfg, 0.3)
    )
    def fa(a) -> str:
        return f"{a[0]:.2f} to {a[1]:.2f}" if isinstance(a, tuple) else f"{a:.2f}"

    src = "\n".join(f"- {t} (a = {fa(a)}; {r})." for t, a, r in ADJ_SOURCES)
    refs = "\n".join(f"- {r}" for r in ADJ_REFERENCES)
    return f"""## Adjustment rate

The mode shares approach the logit equilibrium by the share a of the remaining gap per year (partial adjustment).
In the partial adjustment model of the transport-demand literature the same a is the ratio of the short-run to the
long-run elasticity, and the long-run effect is reached to 90 % after ln 0.1 / ln(1 - a) years:

| a | effect in the first year | years to 90 % |
|---:|---:|---:|
{rows}

Reported values:

{src}
- Rail in Great Britain, over 700 flows: adjustment to the long run takes one to four years; the earlier handbook
  assumption of the full effect within one year (a = 1) is rejected (Meaney et al. 2005). Wardman (2022) gives a
  meta-analysis of the length of the long run (386 observations, 47 studies).
- Panel studies of mode choice find inertia, strongest for the car; models without it overstate the response to
  measures (Cantillo et al. 2007; La Paix Puello et al. 2021; Guajardo Ortega et al. 2024).

The reported ratios span a = {min(rates):.2f} to {max(rates):.2f}. The bound a <= {a_cfg:g} lies inside this range
(time constant {-1 / math.log(1 - a_cfg):.2f} years); a = 1, the fitted value of South Westphalia before the
bound, lies outside it. The studies measure the response of demand to prices and service; the model applies the
ratio to the mode shares, with one rate for all measures (`docs/limitations.md`).

References:

{refs}"""

def md(df: pd.DataFrame, fmt: dict | None = None) -> str:
    fmt = fmt or {}
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---:" if pd.api.types.is_numeric_dtype(df[c]) else "---"
                                                          for c in cols) + "|"]
    for r in df.to_dict("records"):  # keeps integer columns as integers
        cells = []
        for c in cols:
            v = r[c]
            cells.append(fmt.get(c, "{:.2f}").format(v) if isinstance(v, float) else str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def status(ok: bool) -> str:
    return "pass" if ok else "outside tolerance"


def provenance(exclude: tuple[str, ...] = ()) -> str:
    s = dp.summary(dp.rows(), exclude=exclude)
    df = pd.DataFrame(s).T.reset_index(names="city")
    df.loc[len(df)] = ["total", *df.drop(columns="city").sum()]
    return md(df, {})


def no_effect_list() -> str:
    rows = [r for r in dp.rows() if r.get("effect")]
    out = []
    for kind in dp.NO_EFFECT:
        out.append(f"- **{kind}**")
        for city in dp.CITIES:
            names = sorted(r["parameter"] for r in rows if r["city"] == city and r["effect"] == kind)
            if names:
                out.append(f"  - {city}: " + ", ".join(f"`{n}`" for n in names))
    return "\n".join(out)


def parameters() -> str:
    rows = []
    for city in NAMES:
        m = get_city(city).mobility
        lc = ", ".join(f"{k} {v:g}" for k, v in m.lever_calibration.items())
        rows.append(dict(city=NAMES[city], logit_scale=f"{m.logit_scale:g}", logit_adjustment=f"{m.logit_adjustment:g}",
                         value_of_time_base=f"{m.value_of_time_base:g}", lever_calibration=lc or "-"))
    return md(pd.DataFrame(rows))


def transport() -> str:
    parts = []
    summary = []
    for city in ct.ABM_FILES:
        p = ct.pathway_table(city)
        e = ct.effect_table(city)
        base = p[p.scenario == "base year"]
        path = p[p.scenario != "base year"]
        mp = ct.metrics(path.error_pp, path.target)
        me = ct.metrics(e.error_pp)
        summary.append(dict(city=NAMES[city], base_max_pp=float(base.error_pp.abs().max()),
                            pathway_RMSE_pp=mp["RMSE (pp)"], pathway_MAPE_pct=mp["MAPE (%)"],
                            pathway_max_pp=mp["max |error| (pp)"], pathway_tol_pp=ct.TOL_PATHWAY_PP[city],
                            effect_RMSE_pp=me["RMSE (pp)"], effect_max_pp=me["max |error| (pp)"],
                            effect_tol_pp=ct.TOL_EFFECT_RMSE_PP,
                            status=status(mp["max |error| (pp)"] <= ct.TOL_PATHWAY_PP[city]
                                          and me["RMSE (pp)"] <= ct.TOL_EFFECT_RMSE_PP)))
        pt = p.assign(target=100 * p.target, model=100 * p.model).rename(
            columns={"target": "ABM light (%)", "model": "model (%)", "error_pp": "error (pp)"})
        parts.append(f"### {NAMES[city]}: pathway pkm shares\n\n{md(pt)}\n\n"
                     f"### {NAMES[city]}: single-measure effects on the car-driver pkm share (pp)\n\n"
                     f"{md(e.rename(columns={'target_pp': 'ABM light (pp)', 'model_pp': 'model (pp)', 'error_pp': 'error (pp)'}))}")
    return md(pd.DataFrame(summary)) + "\n\n" + "\n\n".join(parts)


def tallinn() -> str:
    co2 = ct.tallinn_direct_co2_2019()
    dh = ct.tallinn_dh_fossil_heat(1.0)
    drift = ct.tallinn_bau_drift_pp()
    rows = pd.DataFrame([
        dict(target="direct CO2 2019 (kt), MAED-City, D3.3", value=f"{ct.TALLINN_DIRECT_CO2_2019:g}",
             model=f"{co2:.1f}", tolerance=f"{100 * ct.TOL_DIRECT_CO2:g} %",
             status=status(abs(co2 / ct.TALLINN_DIRECT_CO2_2019 - 1) <= ct.TOL_DIRECT_CO2)),
        dict(target="fossil district heat from 2040 at PI = 1 (GWh), D3.3 Table 6", value="0",
             model=f"{dh.loc[2040:].max():.3g}", tolerance="1e-9", status=status(bool((dh.loc[2040:] <= 1e-9).all()))),
        dict(target="BAU drift of the car (driver + passenger) pkm share 2019-2023 (pp)", value="0",
             model=f"{drift:.2f}", tolerance=f"{ct.TOL_BAU_DRIFT_PP:g}", status=status(drift <= ct.TOL_BAU_DRIFT_PP)),
    ])
    palm = ct.tallinn_palm_table()
    cdd = ct.tallinn_cdd_table()
    return (md(rows) + "\n\nPALM-4U hot-day temperature change of the pathway against 2019 (K), means within the city boundary, tolerance "
            f"{ct.TOL_PALM_K:g} K:\n\n" + md(palm, {"target_K": "{:.2f}", "model_K": "{:.3f}", "error_K": "{:.3f}"})
            + f"\n\nCDD reduction of the PALM-4U pathway (D3.3 section 5.5.7.6), tolerance {ct.TOL_CDD_PP:g} pp:\n\n"
            + md(cdd))


def granollers() -> str:
    g = ct.granollers_table()
    g["status"] = [status(abs(e) <= 100 * (ct.TOL_GRANOLLERS_2019 if y == 2019 else ct.TOL_GRANOLLERS_TRAJ))
                   for e, y in zip(g.error_pct, g.year, strict=True)]
    return md(g, {"target": "{:g}", "model": "{:.1f}", "error_pct": "{:+.1f}"})


def granollers_fits() -> str:
    """Summary of paper/granollers_recalibration.csv (scripts/fit_granollers.py), if it exists."""
    f = ROOT / "paper" / "granollers_recalibration.csv"
    if not f.exists():
        return "Not yet run (`python scripts/fit_granollers.py`)."
    d = pd.read_csv(f)
    t = d.pivot_table(index=["kind", "name"], columns="variant", values="value", sort=False)
    t = t[[c for c in ("transfer", "free", "band") if c in t.columns]]
    t = t.apply(lambda col: col.map(lambda v: "-" if pd.isna(v) else f"{v:.4g}")).reset_index()
    return md(t)


def identifiability() -> str:
    s = li.summary()
    s["factor"] = s["factor"].map("{:g}".format)
    s["other end"] = s["other end"].map("{:g}".format)
    s["refit factor"] = s["refit factor"].map("{:.3g}".format)
    return md(s, {"objective": "{:.5f}", "objective change (%)": "{:+.2f}", "car-driver share 2050 (pp)": "{:+.2f}",
                  "emissions 2050 (kt)": "{:+.1f}"})


def swf_waste() -> str:
    t = ct.swf_waste_table()
    t["PI"] = t["PI"].map("{:g}".format)
    return md(t, {c: ("{:+.1f}" if "difference (kt)" in c else "{:+.1f}" if "%" in c else "{:.1f}")
                  for c in t.columns if c not in ("PI", "year")})


def superseded() -> str:
    return md(pd.DataFrame([
        dict(target="Tallinn car (driver + passenger) share 2050 at PI = 1 (Vensim run, D2.4)", value="20 %",
             model=f"{100 * ct.tallinn_car_share_2050():.1f} %",
             replaced_by="ABM light all-measures pathway (table above)"),
        dict(target="Naples car share 2050 at PI = 1 (calibrate_naples.py)", value="35 %",
             model=f"{100 * ct.naples_car_share_2050():.1f} %", replaced_by="ABM light all-measures pathway"),
    ]))


def report() -> str:
    return f"""# Calibration

Generated by `scripts/make_calibration_report.py` from `scripts/calibration_targets.py`; checked by
`tests/test_calibration_targets.py`. Model values: pkm method `{ct.PKM_METHOD}` (the regression baseline).

## Parameter provenance

Counts of `docs/data_provenance.csv` per city and type ("source TODO": the source column still names a TODO;
"all": parameters shared by every city).

{provenance()}

Column `effect` of `docs/data_provenance.csv` (`scripts/logit_no_effect.py`, issue #9): each mobility parameter is
perturbed and the model run at PI = 0 and 1; "no effect under logit": no output changes with the logit mode choice
but some do with the pairwise-flow mode choice; "no effect in this configuration": no output changes with either.
Without the parameters of no effect under logit:

{provenance(dp.NO_EFFECT[:1])}

Without the parameters of no effect under logit or in this configuration:

{provenance(dp.NO_EFFECT)}

Parameters per class (city: parameters):

{no_effect_list()}

## Method

- **Transport (Tallinn, Naples, South Westphalia).** Mode choice is a pivot-point logit around the ABM light base
  year with partial adjustment. The calibrated parameters are the logit scale, the adjustment rate, the base value
  of time and one factor per lever (`lever_calibration`). They are fitted jointly to two target
  sets of the ABM light scenario exports (`abm_base_year/abm_light_*.csv`): the passenger-km shares of the
  reference (model: PI = 0) and all-measures scenarios (model: PI = 1) in 2030, 2040 and 2050, and the effect of
  each single measure on the car-driver pkm share (model: PI = 1 with only the corresponding lever active, against
  all levers off). The lever factors are bounded to {li.FIT_BOUNDS[0]:g} to {li.FIT_BOUNDS[1]:g}
  (`factor_bounds` of `sd_knowing.recalibrate_joint`, regsim branch `claude/amazing-albattani-91kpjq`), so factors
  of {li.FIT_BOUNDS[0]:g} and {li.FIT_BOUNDS[1]:g} lie on a bound (section "Identifiability"). The fit itself ran in
  the regsim workspace; this repository holds the resulting values. The adjustment rate is bounded to 0.5 (author
  decision of 11 December 2026, `docs/smoothing.md`): set alone in Tallinn and South Westphalia, with the joint
  refit of `scripts/refit_smoothing.py` (variant `c2`) in Naples. Literature basis: section "Adjustment rate".
- **Base year.** Trip lengths per zone, class and mode come from the ABM light export (`centroid` pkm method), so
  the base-year split is reproduced exactly rather than fitted.
- **Tallinn energy and microclimate.** District-heat boiler efficiency (0.9) and the fossil emission factor of the
  waste CHP (379 t/GWh) are set so that the direct CO2 of 2019 matches MAED-City. The urban-feature effects per
  land-cover class follow the structure of the Vensim sub-model (one shift per output and the 2019 level per
  class) and are fitted jointly to the class levels and the within-class changes 2019 to 2030/2040/2050 of the
  PALM-4U scenario runs (area-weighted, `fit_method="joint"`); an output scale per output matches the city means;
  the CDD coefficient beta is a least-squares fit through the origin to the D3.3 CDD reductions
  (`microclimate.cross_calibrate_beta`).
- **Granollers (transfer case).** No ABM light run exists. The measures at PI = 1 are those of the KNOWING
  pathway figure (traffic calming, parking, road pricing from 2030, cycling and public transport at 66 % of the
  SUMP measures in 2030 and 100 % in 2040, EV 20/55/80 %, PV 79.9 MWp). The logit scale and adjustment are the
  similarity-weighted means of the donors (Tallinn 0.73, Naples 0.27, South Westphalia 0); the lever factors are
  fitted to the transferred single-measure effects at these intensities (knowing-city-dashboards
  `cities/granollers/scripts/transfer.py`); value of time from HEATCO (D55, D56). The reference (PI = 0) keeps the
  2019 energy intensity per inhabitant. The checkpoints of the standalone v8 model are a comparison, not a target.
- **Parameters without effect.** With the logit mode choice, parameters that are constant across years cancel in
  the pivot-point logit (`mode_change_damping`, `attr_offset`, `attr_distinction`, `base_attr_by_mode_and_zone`,
  the destination weighting, the CDD compensation of the base attractiveness, the PT fare `pt_cost_by_zone`); they
  are flagged in `docs/data_provenance.csv` (column `effect`, section "Parameter provenance").

{adjustment_literature()}

## Calibrated parameters

{parameters()}

## Transport: ABM light targets

Tolerances: base-year shares {ct.TOL_BASE_YEAR:g} (share; South Westphalia {ct.TOL_BASE_YEAR_CITY['south_westphalia']:g}, its
surrounding-zone population is calibrated to the MAED-City transport energy); pathway shares max |error| per mode group as listed;
single-measure effects RMSE {ct.TOL_EFFECT_RMSE_PP:g} pp. MAPE is relative to the ABM light share.

{transport()}

## Identifiability

Lever factors on a bound of the joint fit (issue #8), from `scripts/lever_identifiability.py`; South Westphalia
cycling ended at 0.01 and is configured with its refit value since 11 December 2026; Naples cycling ended at 100
and is configured with the value of the joint refit with the adjustment rate at most 0.5. Objective: the
joint-fit terms, sums of squared share errors of the ABM light pathway shares per mode group (reference at PI = 0,
all measures at PI = 1) and of the single-measure effects on the car-driver pkm share. Each factor is profiled from
{li.WIDE_BOUNDS[0]:g} to {li.WIDE_BOUNDS[1]:g} (four points per decade) with logit scale, adjustment and all other
factors at their configured values, and refitted alone within that range ("refit factor"; a joint refit of all
parameters runs in regsim). "Range within 1 %": the factors of the profile whose objective lies within 1 % of its
minimum. Last three columns: change of the 2050 indicators at PI = 1 when the factor is set to the other end of the
fit range.

{identifiability()}

## Tallinn: energy and microclimate

{tallinn()}

## South Westphalia: waste incineration

The fossil part of the waste CHP output is not counted for South Westphalia (`waste_fossil_ef_t_per_gwh = 0`,
decision of Martin Zach, 9 December 2026); the Tallinn factor
({get_city("tallinn").energy_supply.waste_fossil_ef_t_per_gwh:g} t/GWh of heat and power output) is a calibration
residual of the Tallinn direct CO2, not a measured fossil share. The direct CO2 compared with MAED-City (transport
and building fuels) does not contain the waste CHP: {ct.swf_direct_co2_2019():,.1f} kt in 2019 against
{ct.SWF_DIRECT_CO2_2019:,.0f} kt (D3.5) with either factor. The waste CHP enters the total emissions through the
district heat; with the Tallinn factor they would be higher by:

{swf_waste()}

## Granollers: v8 checkpoints (PI = 1)

Tolerance: {100 * ct.TOL_GRANOLLERS_2019:g} % in 2019, {100 * ct.TOL_GRANOLLERS_TRAJ:g} % afterwards (the fit of
the class-R calibration). After 2019 the v8 trajectories are a comparison: the v8 model shifts mode with a street
greening utility of +-2 and car-occupancy measures that the pathway figure does not contain; these checks are
strict `xfail` tests.

{granollers()}

## Granollers: fits to the v8 checkpoints

`scripts/fit_granollers.py` fits the logit scale, adjustment and lever factors of Granollers to the mobility
checkpoints above (bounded least squares on the log ratios; the transferred configuration and four random starts):
`free` with lever factors 0.01 to 100, `band` within 0.27 to 3.5 times the transferred factors (D56). The
configuration `GRANOLLERS` is not changed by the script. Results (`paper/granollers_recalibration.csv`; errors in %, shares at
PI = 1):

{granollers_fits()}

## Superseded targets

Kept as strict `xfail` tests.

{superseded()}
"""


def main() -> int:
    OUT.write_text(report(), encoding="utf-8")
    print(f"-> {OUT.relative_to(ct.ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
