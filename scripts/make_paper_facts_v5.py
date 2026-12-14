"""
make_paper_facts_v5.py

Writes docs/paper_facts_v5.md for paper draft v5: the release-candidate commit, the results of the v5 repository
tasks (identifiability, parameters without effect, Fig. 5 variants, South Westphalia accounting and electricity
balance), the references, the software facts, the test counts and every number of the handover's section 4
recomputed against the value quoted in draft v5.

Reads docs/software_facts.json (scripts/software_facts.py) and docs/logit_no_effect.json; runs the model otherwise.

Usage: python scripts/make_paper_facts_v5.py
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import calibration_targets as ct
import lever_effects as le
import lever_identifiability as li
import logit_no_effect as lne
import make_data_provenance as dp
import make_paper_results as mpr
import pandas as pd
from run_model import ROOT

OUT = ROOT / "docs" / "paper_facts_v5.md"
CITIES = {"tallinn": "Tallinn", "naples": "Naples", "south_westphalia": "South Westphalia", "granollers": "Granollers"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def es(city: str, pi: float) -> pd.DataFrame:
    return ct.model(city, pi)["energy_supply"]


def f1(x: float) -> str:
    return f"{x:,.1f}"


def f2(x: float) -> str:
    return f"{x:.2f}"


# ---------------------------------------------------------------- section 4: value in v5 and current value


def transport_fit() -> tuple[str, str]:
    out_p, out_e = [], []
    for c in ct.ABM_FILES:
        p = ct.pathway_table(c)
        path = p[p.scenario != "base year"]
        mp = ct.metrics(path.error_pp, path.target)
        me = ct.metrics(ct.effect_table(c).error_pp)
        out_p.append(f"{CITIES[c]} {f2(mp['RMSE (pp)'])} / {f2(mp['MAPE (%)'])} / {f2(mp['max |error| (pp)'])}")
        out_e.append(f"{CITIES[c]} {f2(me['RMSE (pp)'])} / {f2(me['max |error| (pp)'])}")
    return "; ".join(out_p), "; ".join(out_e)


def share(city: str, year: int, scenario: str) -> tuple[float, float]:
    p = ct.pathway_table(city)
    r = p[(p.year == year) & (p.scenario == scenario) & (p.group == "car (driver + passenger)")].iloc[0]
    return 100 * r.target, 100 * r.model


def effect(city: str, year: int, lever: str) -> tuple[float, float]:
    e = ct.effect_table(city)
    r = e[(e.year == year) & (e.lever == lever)].iloc[0]
    return r.target_pp, r.model_pp


def ab(t: tuple[float, float], sign: bool = False) -> str:
    f = "{:+.2f}" if sign else "{:.2f}"
    return f"{f.format(t[0])} / {f.format(t[1])}"


def microclimate() -> str:
    palm = ct.tallinn_palm_table().set_index(["output", "year"])
    f4 = pd.read_csv(ROOT / "paper" / "fig4_tallinn_microclimate.csv")
    tot = f4[(f4.year == 2050) & (f4.feature == "total")].set_index(["scenario", "output"]).dT_K
    worst = palm.error_K.abs().idxmax()
    return (
        f"tmax {palm.loc[('tmax', 2050), 'model_K']:.3f}, tmin {palm.loc[('tmin', 2050), 'model_K']:.3f}; "
        f"largest residual {palm.error_K.abs().max():.3f} ({worst[0]} {worst[1]}); BAU part tmax "
        f"{tot[('BAU', 'tmax')]:.3f}, tmin {tot[('BAU', 'tmin')]:.3f}"
    )


def cdd() -> str:
    m = ct.model("tallinn", 1.0)["microclimate"]
    red = ct.tallinn_cdd_table().set_index("year")
    return (
        f"{m.loc[2019, 'cdd']:.1f} (2019), {m.loc[2050, 'cdd']:.1f} (2050); reduction "
        f"{red.loc[2050, 'model_pct']:.2f} % (D3.3: {red.loc[2050, 'target_pct']:.1f} %)"
    )


def results_table() -> str:
    rows = []
    for c, name in CITIES.items():
        for pi in (0.0, 1.0):
            e = es(c, pi).total_emissions_kt
            fe = ct.model(c, pi)["energy_demand"].loc[2050, "total_final_energy"]
            rows.append(
                f"{name} PI {pi:g}: {e.loc[2019]:.1f} / {e.loc[2030]:.1f} / {e.loc[2050]:.1f} kt, "
                f"{e.sum() / 1000:.2f} Mt, {fe:,.0f} GWh"
            )
    return "; ".join(rows)


def tallinn_parts() -> str:
    e = es("tallinn", 1.0).loc[2050]
    return (
        f"grid import {e.em_elec_imp:.1f}, transport {e.em_transport:.1f}, other {e.em_other:.1f}, district heat "
        f"{e.em_dh:.1f}; electricity demand {e.total_electricity_demand:,.0f} GWh"
    )


def tallinn_grid_share() -> str:
    e = es("tallinn", 1.0).loc[2019]
    return (
        f"{100 * e.em_elec_imp / e.total_emissions_kt:.0f} % ({e.em_elec_imp:,.1f} of {e.total_emissions_kt:,.1f} kt)"
    )


def naples() -> str:
    b, p = es("naples", 0.0), es("naples", 1.0)
    return (
        f"local fossil power {b.loc[2019, 'em_elec_prod']:,.1f} kt (2019, BAU); 2050 PI = 1 transport "
        f"{p.loc[2050, 'em_transport']:.1f} kt; net import 2019 {b.loc[2019, 'net_imported_electricity']:.1f} GWh"
    )


def swf() -> str:
    b, p = es("south_westphalia", 0.0), es("south_westphalia", 1.0)
    fe = ct.model("south_westphalia", 1.0)["energy_demand"].loc[2019, "total_final_energy"]
    fin = f"; final energy 2019 {fe / 1000:.1f} TWh"
    return (
        f"direct CO2 2019 {b.loc[2019, 'emissions_direct_combustion_kt']:,.0f} kt, BAU 2050 "
        f"{b.loc[2050, 'emissions_direct_combustion_kt']:,.0f} kt{fin}; 2050 PI = 1 transport "
        f"{p.loc[2050, 'em_transport']:.1f} kt"
    )


def land_sink() -> str:
    lu = ct.model("south_westphalia", 1.0)["land_use"] / 1000
    r = lu.loc[2050]
    return (
        f"baseline {lu.loc[2019, 'sink_baseline']:.2f} (2019), {r.sink_baseline:.2f} (2050); 2050 PI = 1: "
        f"afforestation {r.sink_afforestation:.2f}, backlanes {r.sink_backlanes:.2f}, mixed forest "
        f"{r.sink_mixed_forest:.2f}, wind land {r.sink_wind_land:.2f}, total {r.sink_total:.2f}"
    )


def lever_rows() -> pd.DataFrame:
    return le.table(1.0).set_index(["city", "lever"])


def granollers(lev: pd.DataFrame) -> str:
    f8 = pd.read_csv(ROOT / "paper" / "fig8b_granollers_car_share.csv")
    conf = f8[f8.variant.str.contains("current configuration") & (f8.scenario != "BAU")]
    g = ct.granollers_table()
    fossil = g[(g.variable == "car fossil (km/cap/yr)") & (g.year == 2050)].iloc[0]
    col = "car-driver pkm share (pp)"
    first = conf.sort_values("year").iloc[0]
    last = conf[conf.year == 2050].iloc[0]
    return (
        f"car-driver share {first.car_driver_pct:.1f} -> {last.car_driver_pct:.1f} % (PI = 1, 2050); lever "
        f"effects 2050: PT time {lev.loc[('granollers', 'pt_traveltime'), col]:.2f}, road pricing "
        f"{lev.loc[('granollers', 'road_pricing'), col]:.2f}, capacity {lev.loc[('granollers', 'capacity'), col]:.2f}"
        f" pp; EV {lev.loc[('granollers', 'ev'), 'emissions (kt)']:.1f} kt; v8 car fossil 2050 "
        f"{fossil.target:g} vs {fossil.model:.0f} km/cap/yr"
    )


def lever_kt(lev: pd.DataFrame) -> str:
    k = "emissions (kt)"
    t = ", ".join(
        f"{n} {lev.loc[('tallinn', lv), k]:.1f}"
        for lv, n in (
            ("district_heating", "district heating"),
            ("industry", "industry"),
            ("services", "services"),
            ("ev", "EV"),
            ("households", "households"),
        )
    )
    return (
        f"Tallinn: {t}; EV Naples {lev.loc[('naples', 'ev'), k]:.1f}, South Westphalia "
        f"{lev.loc[('south_westphalia', 'ev'), k]:,.1f}"
    )


def transport_share() -> str:
    out = []
    for c in ("naples", "south_westphalia", "granollers", "tallinn"):
        e = es(c, 1.0).loc[2050]
        out.append(f"{CITIES[c]} {100 * e.em_transport / e.total_emissions_kt:.0f} %")
    return ", ".join(out)


def commits() -> str:
    log = git("log", "--format=%H%x00%an%x00%B%x01").split("\x01")
    log = [c for c in log if c.strip()]
    trailers = [m for c in log for m in re.findall(r"Co-Authored-By: (Claude[^<]*)<", c)]
    by_claude = sum(1 for c in log if c.split("\x00")[1].strip() == "Claude")
    kinds = pd.Series([t.strip() for t in trailers]).value_counts().tolist()
    return (
        f"{len(log)} in total, {by_claude} authored by Claude ({len(trailers)} Claude co-author trailers, "
        f"{' / '.join(map(str, kinds))} by model version)"
    )


def provenance() -> str:
    data = dp.rows()
    s = pd.DataFrame(dp.summary(data)).T.sum()
    return (
        f"{len(data)} parameters: " + " / ".join(str(int(s[t])) for t in dp.TYPES) + f"; {int(s['source TODO'])} TODO"
    )


def section4() -> pd.DataFrame:
    path, eff = transport_fit()
    lev = lever_rows()
    rows = [
        (
            "Transport fit, pathway RMSE / MAPE / max (pp, %, pp)",
            "Tallinn 1.20 / 3.97 / 2.14; Naples 1.54 / 4.29 / 2.81; South Westphalia 1.58 / 3.49 / 3.55",
            path,
        ),
        (
            "Single-measure RMSE / max (pp)",
            "Tallinn 1.07 / 3.88; Naples 0.54 / 0.88; South Westphalia 1.28 / 2.68",
            eff,
        ),
        (
            "Tallinn car share (driver + passenger) 2050, ABM light / model",
            "reference 51.76 / 50.31; all measures 29.87 / 27.92",
            f"reference {ab(share('tallinn', 2050, 'reference'))}; "
            f"all measures {ab(share('tallinn', 2050, 'all_measures'))}",
        ),
        (
            "Tallinn single-measure effects 2050 (pp), ABM / model",
            "area toll -10.00 / -12.24; road pricing -4.55 / -4.86; EV +0.84 / +4.72",
            f"area toll {ab(effect('tallinn', 2050, 'area_toll'))}; "
            f"road pricing {ab(effect('tallinn', 2050, 'road_pricing'))}"
            f"; EV {ab(effect('tallinn', 2050, 'ev'), sign=True)}",
        ),
        (
            "Naples car share 2050, ABM / model",
            "reference 58.59 / 61.21; all measures 38.10 / 38.89; road pricing 2040 -6.64 / -6.04",
            f"reference {ab(share('naples', 2050, 'reference'))}; all measures "
            f"{ab(share('naples', 2050, 'all_measures'))}; "
            f"road pricing 2040 {ab(effect('naples', 2040, 'road_pricing'))}",
        ),
        (
            "South Westphalia effects 2040, ABM / model",
            "PT travel time -0.38 / -3.07; road pricing -3.16 / -1.45",
            f"PT travel time {ab(effect('south_westphalia', 2040, 'pt_traveltime'))}; road pricing "
            f"{ab(effect('south_westphalia', 2040, 'road_pricing'))}",
        ),
        (
            "Tallinn microclimate 2050 (K)",
            "tmax -0.076, tmin -0.165; largest residual 0.051 (tmax 2030); BAU part tmax -0.035, tmin -0.069",
            microclimate(),
        ),
        ("Tallinn CDD", "8.6 (2019), 15.0 (2050); reduction 1.39 % (D3.3: 1.2 %)", cdd()),
        ("Tallinn direct CO2 2019", "901.1 kt", f"{ct.tallinn_direct_co2_2019():.1f} kt"),
        (
            "Tallinn 2050 PI = 1 parts (kt)",
            "grid import 87.5, transport 44.5, other 11.7, district heat 0.3; electricity demand 4,502 GWh",
            tallinn_parts(),
        ),
        ("Tallinn 2019 grid import share", "65 % (1,706.8 of 2,607.9 kt)", tallinn_grid_share()),
        (
            "Naples",
            "local fossil power 1,285.2 kt (2019, BAU); 2050 PI = 1 transport 173.0 kt; net import 2019 -533.6 GWh",
            naples(),
        ),
        (
            "South Westphalia",
            "direct CO2 2019 9,229 kt, BAU 2050 8,301 kt; final energy 2019 49.3 TWh; 2050 PI = 1 transport 195.7 kt",
            swf(),
        ),
        (
            "South Westphalia land sink (Mt/a)",
            "baseline 6.21 (2019), 6.94 (2050); 2050 PI = 1: afforestation 0.45, "
            "backlanes 0.53, mixed forest 0.16, wind land -0.26, total 7.82",
            land_sink(),
        ),
        (
            "Granollers",
            "car-driver share 58.1 -> 51.6 % (PI = 1, 2050); lever effects 2050: PT time 3.15, road pricing "
            "2.98, capacity 1.99 pp; EV 43.0 kt; v8 car fossil 2050 111 vs 752 km/cap/yr",
            granollers(lev),
        ),
        (
            "Lever effects 2050 (kt)",
            "Tallinn: district heating 228.1, industry 139.2, services 130.6, EV 99.8, "
            "households 73.3; EV Naples 208.7, South Westphalia 1,416.5",
            lever_kt(lev),
        ),
        (
            "Remaining transport share of 2050 PI = 1 emissions",
            "Naples 87 %, South Westphalia 97 %, Granollers 53 %, Tallinn 31 %",
            transport_share(),
        ),
        ("Commits", "143 in total, 121 authored by Claude (121 + 4 co-author trailers by model version)", commits()),
        (
            "Provenance (observed / DM output / calibrated / literature (release candidate only) / assumed / TODO)",
            "273 parameters: 30 / 105 / 24 / 114; 19 TODO",
            provenance(),
        ),
    ]
    return pd.DataFrame(rows, columns=["item", "v5", "release candidate"])


V5_MAIN, V5_FIGURES = "6918933", "ff05a52"  # state of main and of the figure data used by draft v5
SWF_CYCLING = "South Westphalia cycling factor 0.01 -> 0.273 (author decision of 11 December 2026, issue #8)"
ADJUSTMENT = (
    "adjustment rate at most 0.5 in Tallinn, Naples and South Westphalia (author decision of 11 December 2026, "
    "docs/smoothing.md)"
)
CAUSES = {
    "Commits": "commits of the v5 repository tasks (this branch)",
    "Provenance (observed / DM output / calibrated / literature (release candidate only) / assumed / TODO)": "Task 1: "
    "sources of the Granollers transfer, "
    "bau_row_ratio, electrolysis_follows_h2_demand and South Westphalia vkm_from_driver_km / "
    "car_fossil_efficiency_index added; nine TODO sources resolved; new type literature for the adjustment rate "
    "(bound 0.5 inside the short-run / long-run ratios of the literature, docs/calibration.md); "
    "dh_chp_boiler_import_heat of Tallinn and South Westphalia added (14 December 2026)",
}


POPULATION = (
    "trips of the population change and gradual fossil phase-out (`1ebf5aa`, CHANGELOG Unreleased, 14 December 2026)"
)
# items whose value differs between 86c6c55 and 1ebf5aa (section 4 run at both commits, 14 December 2026)
POPULATION_ITEMS = {
    "Transport fit, pathway RMSE / MAPE / max (pp, %, pp)",
    "Single-measure RMSE / max (pp)",
    "Tallinn car share (driver + passenger) 2050, ABM light / model",
    "Tallinn single-measure effects 2050 (pp), ABM / model",
    "Naples car share 2050, ABM / model",
    "South Westphalia effects 2040, ABM / model",
    "Tallinn 2050 PI = 1 parts (kt)",
    "Naples",
    "South Westphalia",
    "Lever effects 2050 (kt)",
    "Remaining transport share of 2050 PI = 1 emissions",
}
# of these, items whose value at 86c6c55 equals draft v5 (changed by 1ebf5aa only)
POPULATION_ONLY = {"Remaining transport share of 2050 PI = 1 emissions"}
DH_HEAT = (
    "heat of fossil CHP plants of the supply table fills the district-heat gap in Tallinn and South Westphalia "
    "instead of the electric boilers (`dh_chp_boiler_import_heat`, CHANGELOG Unreleased, 14 December 2026)"
)
# items whose value differs between 1ebf5aa (switch off) and the switch on (section 4 run at both, 14 December 2026)
DH_HEAT_ONLY = {"Tallinn 2019 grid import share"}


def cause(item: str) -> str:
    """Cause of a changed section-4 value: the decisions of 11 December 2026 and the model fixes of 14 December."""
    if item in CAUSES:
        return CAUSES[item]
    if item in POPULATION_ONLY:
        return POPULATION
    if item in DH_HEAT_ONLY:
        return DH_HEAT
    if "South Westphalia" not in item and ("Tallinn" in item or "Naples" in item):
        dec = ADJUSTMENT
    else:
        dec = f"{SWF_CYCLING}; {ADJUSTMENT}"
    return f"{dec}; {POPULATION}" if item in POPULATION_ITEMS else dec


def same(a: str, b: str) -> bool:
    norm = lambda x: re.sub(r"[\s,+]", "", x.replace("\u2212", "-").replace("->", "→"))  # noqa: E731
    return norm(a) == norm(b)


def unchanged_files() -> str:
    def diff(rev: str, paths: list[str]) -> list[str]:
        return [f for f in git("diff", "--name-only", rev, "HEAD", "--", *paths).splitlines() if f]

    d1 = diff(V5_MAIN, ["docs/results_table.md", "docs/levers.md"])
    d2 = diff(V5_FIGURES, ["paper/*.csv"])
    return (
        f"`docs/results_table.md` and `docs/levers.md` against `{V5_MAIN}`: "
        f"{'identical' if not d1 else 'changed: ' + ', '.join(d1)}. Figure data `paper/*.csv` against "
        f"`{V5_FIGURES}`: {'identical' if not d2 else 'changed: ' + ', '.join(f'`{f}`' for f in d2)}."
    )


def md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(lines)


def doc_block(path: Path, name: str) -> str:
    t = path.read_text(encoding="utf-8")
    return t[
        t.index(f"<!-- {name}:start -->") + len(f"<!-- {name}:start -->") : t.index(f"<!-- {name}:end -->")
    ].strip()


def doc_section(path: Path, heading: str) -> str:
    t = path.read_text(encoding="utf-8")
    i = t.index(heading) + len(heading)
    j = t.find("\n## ", i)
    return t[i : j if j > 0 else None].strip()


def software_facts() -> str:
    t = (ROOT / "docs" / "software_facts.md").read_text(encoding="utf-8")
    return t.split("\n", 1)[1].strip().replace("\n## ", "\n### ")


def identifiability() -> str:
    s = li.summary()
    return md(s.assign(**{c: s[c].map(lambda v: f"{v:.4g}" if isinstance(v, float) else v) for c in s.columns}))


def no_effect() -> str:
    data = dp.rows()
    lines = []
    for label, ex in (
        ("all", ()),
        ("without no effect under logit", dp.NO_EFFECT[:1]),
        ("without both classes", dp.NO_EFFECT),
    ):
        s = pd.DataFrame(dp.summary(data, exclude=ex)).T.sum()
        n = sum(1 for r in data if r.get("effect", "") not in ex)
        lines.append(
            f"| {label} | {n} | " + " | ".join(str(int(s[t])) for t in dp.TYPES) + f" | {int(s['source TODO'])} |"
        )
    cnt = {k: sum(1 for r in data if r.get("effect") == k) for k in dp.NO_EFFECT}
    head = "| parameters | rows | " + " | ".join(dp.TYPES) + " | source TODO |\n|" + "---|" * (len(dp.TYPES) + 3)
    return (
        ", ".join(f"{v} rows {k}" for k, v in cnt.items())
        + f" (`scripts/{Path(lne.__file__).name}`).\n\n"
        + head
        + "\n"
        + "\n".join(lines)
    )


def report(sw: dict) -> str:
    commit, tag = (
        git("rev-parse", "--short", "HEAD"),
        git("describe", "--tags", "--exact-match", "HEAD")
        if subprocess.run(
            ["git", "describe", "--tags", "--exact-match", "HEAD"], cwd=ROOT, capture_output=True
        ).returncode
        == 0
        else "none",
    )
    s4 = section4()
    s4["changed"] = ["no" if same(a, b) else "yes" for a, b in zip(s4.v5, s4["release candidate"], strict=True)]
    s4["cause"] = [cause(i) if c == "yes" else "" for i, c in zip(s4["item"], s4["changed"], strict=True)]
    tests = sw.get("tests", {})
    counts = ", ".join(f"{n} {k}" for k, n in tests.get("counts", {}).items())
    f8 = pd.read_csv(ROOT / "paper" / "fig8b_granollers_car_share.csv")
    return f"""# Facts for paper draft v5

Generated by `scripts/make_paper_facts_v5.py` at commit `{commit}` (tag: {tag}; the release-candidate tag
`v1.0.0-rc1` is set on `main` after the merge). Pkm method `{ct.PKM_METHOD}`. Earlier facts: `docs/paper_facts.md`.

## Tests

{counts} in {tests.get("seconds", float("nan")) / 60:.1f} min (Python {tests.get("python")}, PySD
{"installed" if tests.get("pysd") else "not installed"}, commit `{tests.get("commit")}`;
`scripts/software_facts.py --tests`).
CI runs Python 3.11 and 3.13.

## Identifiability of the lever factors on a bound (Task 3, issue #8)

From `scripts/lever_identifiability.py`; section "Identifiability" of `docs/calibration.md`. South Westphalia
cycling is configured with its refit value 0.273 (author decision of 11 December 2026). Naples cycling comes from
the joint refit with the adjustment rate at most 0.5 (author decision of 11 December 2026, `docs/smoothing.md`); the
other factors are those of the joint fit.

{identifiability()}

## Parameters without effect under logit (Task 4, issue #9)

{no_effect()}

## Fig. 5 variants: Granollers car-driver pkm share (Task 5)

`paper/fig8b_granollers_car_share.csv`, `paper/README.md`. Fig. 5 of the paper
(`paper/figures/fig5_granollers_transfer`) shows the current configuration with the D69 band, for the emissions
(`paper/granollers_emissions_band.csv`) and the car-driver share; the variant with Tallinn's parameters stays in
the CSV only.

{mpr.variants_table(f8)}

## South Westphalia: waste accounting and electricity balance (Task 6)

{doc_section(ROOT / "docs" / "calibration.md", "## South Westphalia: waste incineration")}

Electricity and hydrogen balance 2050 at PI = 1 against IESopt NY 2050 (`docs/port_verification.md`, GWh):

{doc_block(ROOT / "docs" / "port_verification.md", "iesopt-swf-balance")}

Land sink against an inventory: no inventory data in the repository; the data needed are named in
`docs/port_verification.md`, section "Land use".

## References (Task 7)

`docs/paper_references.md` (`scripts/make_paper_references.py`): the published Vensim sub-models, the domain-model
data sets, HEATCO D5, regsim with the donor weighting and the commits that produced the Granollers weights.

## Software facts (Task 8)

{software_facts()}

## Numbers quoted in draft v5

{unchanged_files()}

{md(s4)}
"""


def main() -> int:
    sw = json.loads((ROOT / "docs" / "software_facts.json").read_text(encoding="utf-8"))
    OUT.write_text(report(sw), encoding="utf-8")
    print("->", OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
