"""Smoothing study of the trajectories (paper v5 addendum, Task C): writes docs/smoothing.md, docs/smoothing_metrics.csv
and docs/figures/smoothing_<city>.png.

Variants per city: (i) ``current`` configuration; (ii) ``c1``: keyframe trajectories interpolated with PCHIP
(``CityConfig.interpolation = "pchip"``); (iii) ``c2``: transport parameters of the joint refit with the adjustment rate
at most 0.5 (``docs/smoothing_refits.json`` from ``scripts/refit_smoothing.py``); (iv) ``c1_c2``: both, with the refit
under PCHIP. Granollers has no ABM light targets and is shown for (i) and (ii) only. The configuration in
``city_config.py`` is not changed: each variant replaces the city configuration for its runs only.

Usage: python scripts/make_smoothing_report.py
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import json
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import openpyxl  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import calibration_targets as ct  # noqa: E402
import run_model  # noqa: E402
from make_calibration_report import md  # noqa: E402
from refit_smoothing import install_pre_decision  # noqa: E402

import city_config  # noqa: E402
import interpolation  # noqa: E402

install_pre_decision(city_config)  # the study compares against the configuration before the decision

REFITS = ROOT / "docs" / "smoothing_refits.json"
OUT_MD = ROOT / "docs" / "smoothing.md"
OUT_CSV = ROOT / "docs" / "smoothing_metrics.csv"
FIG_DIR = ROOT / "docs" / "figures"
NAMES = {"tallinn": "Tallinn", "naples": "Naples", "south_westphalia": "South Westphalia", "granollers": "Granollers"}
VARIANTS = {
    "current": "(i) current",
    "c1": "(ii) C1 PCHIP",
    "control": "control refit",
    "c2": "(iii) C2 refit",
    "c1_c2": "(iv) C1 + C2",
    "c2_alone": "adjustment 0.5 alone",
}
ABM_CITIES = list(ct.ABM_FILES)
YEARS = np.arange(2019, 2051)
ADJUSTMENT_MAX = 0.5  # upper bound of the adjustment rate in C2
TOL_MOVE = 0.10  # relative change of a refitted parameter reported as a move
COLOURS = {
    "current": "#000000",
    "c1": "#E69F00",
    "control": "#999999",
    "c2": "#0072B2",
    "c1_c2": "#CC79A7",
    "c2_alone": "#009E73",
}


def load_refits() -> dict:
    d = json.loads(REFITS.read_text())
    return {(f["city"], f["variant"]): f for f in d["fits"]} | {"_meta": d}


def config(city: str, variant: str, refits: dict):
    base = getattr(city_config, run_model.CITIES[city])
    interp = "pchip" if variant in ("c1", "c1_c2") else "linear"
    mob = copy.copy(base.mobility)
    if variant in ("control", "c2", "c1_c2"):
        p = refits[(city, variant)]["params"]
        mob.lever_calibration = {**mob.lever_calibration, **{k[4:]: v for k, v in p.items() if k.startswith("cal:")}}
        mob.logit_scale, mob.logit_adjustment = p["logit_scale"], p["logit_adjustment"]
    if variant == "c2_alone":
        mob.logit_adjustment = min(mob.logit_adjustment, ADJUSTMENT_MAX)
    return dataclasses.replace(base, mobility=mob, interpolation=interp)


def _clear():
    ct.model.cache_clear()
    ct.single_lever_split.cache_clear()


@contextlib.contextmanager
def installed(city: str, cfg):
    """Make ``cfg`` the configuration of ``city`` for every run inside the block."""
    name = run_model.CITIES[city]
    old = getattr(city_config, name)
    setattr(city_config, name, cfg)
    _clear()
    try:
        yield
    finally:
        setattr(city_config, name, old)
        _clear()


def kink(series: pd.Series) -> tuple[float, int]:
    """Largest absolute second difference and its (centre) year."""
    d2 = series.diff().diff().shift(-1).dropna()
    i = d2.abs().idxmax()
    return float(abs(d2[i])), int(i)


def evaluate(city: str) -> tuple[dict, dict]:
    """Metrics and trajectories (PI = 0 and 1) of the current configuration of ``city``."""
    out, traj = {}, {}
    for pi in (0.0, 1.0):
        m = ct.model(city, pi)
        car = 100 * m["mobility"]["centroid.modal_split.car"]
        em = m["energy_supply"]["total_emissions_kt"]
        tag = "pi1" if pi else "bau"
        traj[tag] = pd.DataFrame({"car_driver_share_pct": car, "total_emissions_kt": em})
        out[f"car_driver_share_2050_{tag}_pct"] = float(car.loc[2050])
        out[f"emissions_2050_{tag}_kt"] = float(em.loc[2050])
        out[f"cumulative_emissions_{tag}_Mt"] = float(em.loc[2019:2050].sum() / 1000)
        for key, s in (("car_driver_share", car), ("emissions", em)):
            v, y = kink(s)
            out[f"kink_{key}_{tag}"], out[f"kink_{key}_{tag}_year"] = v, y
    if city in ABM_CITIES:
        p = ct.pathway_table(city)
        e = ct.effect_table(city)
        path = p[p.scenario != "base year"]
        mp, me = ct.metrics(path.error_pp, path.target), ct.metrics(e.error_pp, e.target_pp / 100)
        out |= {
            "base_year_max_pp": float(p[p.scenario == "base year"].error_pp.abs().max()),
            "pathway_rmse_pp": mp["RMSE (pp)"],
            "pathway_mape_pct": mp["MAPE (%)"],
            "pathway_max_pp": mp["max |error| (pp)"],
            "effect_rmse_pp": me["RMSE (pp)"],
            "effect_mape_pct": me["MAPE (%)"],
            "effect_max_pp": me["max |error| (pp)"],
        }
    if city == "tallinn":
        out |= {
            "tallinn_direct_co2_2019_kt": ct.tallinn_direct_co2_2019(),
            "tallinn_bau_drift_pp": ct.tallinn_bau_drift_pp(),
            "tallinn_palm_max_K": float(ct.tallinn_palm_table().error_K.abs().max()),
            "tallinn_cdd_max_pp": float(ct.tallinn_cdd_table().error_pp.abs().max()),
        }
    if city == "granollers":
        g = ct.granollers_table()
        out |= {
            "granollers_2019_max_pct": float(g[g.year == 2019].error_pct.abs().max()),
            "granollers_trajectory_max_pct": float(g[g.year != 2019].error_pct.abs().max()),
        }
    return out, traj


def run_all(refits: dict) -> tuple[pd.DataFrame, dict]:
    rows, trajs = [], {}
    for city in [*ABM_CITIES, "granollers"]:
        for v in VARIANTS if city in ABM_CITIES else ("current", "c1"):
            with installed(city, config(city, v, refits)):
                m, t = evaluate(city)
            rows.append({"city": city, "variant": v, **m})
            trajs[(city, v)] = t
            print(f"{city:17s} {v:8s} done", flush=True)
    return pd.DataFrame(rows), trajs


# ---- tables -----------------------------------------------------------------------------------------------------


def comparison(df: pd.DataFrame, city: str) -> str:
    d = df[df.city == city].set_index("variant")
    rows = []
    spec = [
        ("pathway RMSE / MAPE / max (pp, %, pp)", ("pathway_rmse_pp", "pathway_mape_pct", "pathway_max_pp"), "{:.2f}"),
        (
            "single-measure RMSE / MAPE / max (pp, %, pp)",
            ("effect_rmse_pp", "effect_mape_pct", "effect_max_pp"),
            "{:.2f}",
        ),
        ("base year max (pp)", ("base_year_max_pp",), "{:.3f}"),
        (
            "car-driver share 2050 BAU / PI = 1 (%)",
            ("car_driver_share_2050_bau_pct", "car_driver_share_2050_pi1_pct"),
            "{:.2f}",
        ),
        ("emissions 2050 BAU / PI = 1 (kt)", ("emissions_2050_bau_kt", "emissions_2050_pi1_kt"), "{:.1f}"),
        (
            "cumulative emissions 2019-2050 BAU / PI = 1 (Mt)",
            ("cumulative_emissions_bau_Mt", "cumulative_emissions_pi1_Mt"),
            "{:.2f}",
        ),
        (
            "kink car-driver share PI = 1 (pp, year)",
            ("kink_car_driver_share_pi1", "kink_car_driver_share_pi1_year"),
            None,
        ),
        ("kink emissions PI = 1 (kt, year)", ("kink_emissions_pi1", "kink_emissions_pi1_year"), None),
        ("kink car-driver share BAU (pp, year)", ("kink_car_driver_share_bau", "kink_car_driver_share_bau_year"), None),
        ("kink emissions BAU (kt, year)", ("kink_emissions_bau", "kink_emissions_bau_year"), None),
        ("Tallinn direct CO2 2019 (kt)", ("tallinn_direct_co2_2019_kt",), "{:.1f}"),
        ("Tallinn BAU drift 2019-2023 (pp)", ("tallinn_bau_drift_pp",), "{:.2f}"),
        ("Tallinn PALM-4U max error (K)", ("tallinn_palm_max_K",), "{:.3f}"),
        ("Tallinn CDD max error (pp)", ("tallinn_cdd_max_pp",), "{:.2f}"),
        (
            "Granollers v8 checkpoints max error 2019 / comparison 2025-2050 (%)",
            ("granollers_2019_max_pct", "granollers_trajectory_max_pct"),
            "{:.1f}",
        ),
    ]
    for label, cols, fmt in spec:
        if cols[0] not in d.columns or d[cols[0]].isna().all():
            continue
        row = {"quantity": label}
        for v in d.index:
            vals = [d.loc[v, c] for c in cols]
            if fmt is None:  # kink: value and year
                k = "{:.3f}" if "share" in cols[0] else "{:.1f}"
                row[VARIANTS[v]] = f"{k.format(vals[0])} ({int(vals[1])})"
            else:
                row[VARIANTS[v]] = " / ".join(fmt.format(x) for x in vals)
        rows.append(row)
    return md(pd.DataFrame(rows))


def c1_changes(df: pd.DataFrame) -> str:
    """Change of every metric from (i) to (ii)."""
    rows = []
    keys = [c for c in df.columns if c not in ("city", "variant") and not c.endswith("_year")]
    for city in df.city.unique():
        d = df[df.city == city].set_index("variant")
        for k in keys:
            a, b = d.loc["current", k], d.loc["c1", k]
            if pd.isna(a):
                continue
            rows.append(
                {"city": NAMES[city], "metric": k, "current": float(a), "C1 PCHIP": float(b), "change": float(b - a)}
            )
    return md(pd.DataFrame(rows), {"current": "{:.4g}", "C1 PCHIP": "{:.4g}", "change": "{:+.3g}"})


def c1_components() -> str:
    """Change of the cumulative emissions 2019-2050 from (i) to (ii) by component (kt; components with |change| of at
    least 1 kt), and of the sum of the grid emission factor over the years."""
    rows = []
    for city in [*ABM_CITIES, "granollers"]:
        base = getattr(city_config, run_model.CITIES[city])
        gef = base.energy_supply.grid_emission_factor
        with interpolation.mode("pchip"):
            g1 = interpolation.series(gef, YEARS).sum()
        g0 = interpolation.series(gef, YEARS).sum()
        for pi in (0.0, 1.0):
            a = run_model.run(base, pi, ct.PKM_METHOD)["energy_supply"]
            b = run_model.run(dataclasses.replace(base, interpolation="pchip"), pi, ct.PKM_METHOD)["energy_supply"]
            diff = (b - a).loc[2019:2050].sum()
            comps = {c: float(diff[c]) for c in a.columns if c.startswith("em_") and abs(diff[c]) >= 1}
            rows.append(
                {
                    "city": NAMES[city],
                    "PI": pi,
                    "total (kt)": float(diff["total_emissions_kt"]),
                    "by component (kt)": ", ".join(f"`{c}` {v:+.0f}" for c, v in comps.items()) or "-",
                    "grid emission factor, sum 2019-2050": f"{g0:.3f} -> {g1:.3f} ({100 * (g1 / g0 - 1):+.1f} %)",
                    "keyframes": ", ".join(f"{y}: {v:g}" for y, v in sorted(gef.items())),
                }
            )
    return md(pd.DataFrame(rows), {"PI": "{:g}", "total (kt)": "{:+.0f}"})


def summary(df: pd.DataFrame) -> str:
    rows = []
    for city in [*ABM_CITIES, "granollers"]:
        for _, r in df[df.city == city].iterrows():
            rows.append(
                {
                    "city": NAMES[city],
                    "variant": VARIANTS[r.variant],
                    "kink car-driver share PI = 1 (pp)": f"{r.kink_car_driver_share_pi1:.3f} "
                    f"({int(r.kink_car_driver_share_pi1_year)})",
                    "kink emissions PI = 1 (kt)": f"{r.kink_emissions_pi1:.1f} ({int(r.kink_emissions_pi1_year)})",
                    "pathway RMSE (pp)": r.get("pathway_rmse_pp", np.nan),
                    "single-measure RMSE (pp)": r.get("effect_rmse_pp", np.nan),
                    "cumulative emissions PI = 1 (Mt)": r.cumulative_emissions_pi1_Mt,
                }
            )
    return md(pd.DataFrame(rows)).replace("| nan |", "| - |").replace("| nan |", "| - |")


def refit_table(refits: dict) -> tuple[str, str, str]:
    rows, moves, drift = [], [], []
    for city in ABM_CITIES:
        cur = getattr(city_config, run_model.CITIES[city]).mobility
        current = {
            **{f"cal:{k}": v for k, v in cur.lever_calibration.items()},
            "logit_scale": cur.logit_scale,
            "logit_adjustment": cur.logit_adjustment,
        }
        fits = {v: refits[(city, v)] for v in ("control", "c2", "c1_c2")}
        for k in fits["c2"]["params"]:
            r = {"city": NAMES[city], "parameter": k.replace("cal:", "lever factor "), "configured": current[k]}
            for v, f in fits.items():
                r[{"control": "control fit", "c2": "C2", "c1_c2": "C1 + C2"}[v]] = f["params"][k]
            rows.append(r)
            ref = fits["control"]["params"][k]
            for v in ("c2", "c1_c2"):
                rel = fits[v]["params"][k] / ref - 1
                if k != "logit_adjustment" and abs(rel) > TOL_MOVE:
                    moves.append(
                        f"{NAMES[city]} {k.replace('cal:', '')} ({VARIANTS[v]}: {ref:.4g} -> "
                        f"{fits[v]['params'][k]:.4g}, {100 * rel:+.0f} %)"
                    )
            rel = ref / current[k] - 1
            if k != "logit_adjustment" and abs(rel) > TOL_MOVE:
                drift.append(f"{NAMES[city]} {k.replace('cal:', '')} {current[k]:.4g} -> {ref:.4g}")
        rows.append(
            {
                "city": NAMES[city],
                "parameter": "time constant -1/ln(1 - a) (years)",
                "configured": tau(current["logit_adjustment"]),
                **{
                    lab: tau(fits[v]["params"]["logit_adjustment"])
                    for v, lab in (("control", "control fit"), ("c2", "C2"), ("c1_c2", "C1 + C2"))
                },
            }
        )
        rows.append(
            {
                "city": NAMES[city],
                "parameter": "loss pathway / effects (sum of squares)",
                "configured": np.nan,
                **{
                    lab: f"{fits[v]['loss_pathway']:.5f} / {fits[v]['loss_effects']:.5f}"
                    for v, lab in (("control", "control fit"), ("c2", "C2"), ("c1_c2", "C1 + C2"))
                },
            }
        )
    t = pd.DataFrame(rows)
    fmt = {c: "{:.4g}" for c in ("configured", "control fit", "C2", "C1 + C2")}
    table = md(t, fmt).replace("| nan |", "| - |")
    return table, "; ".join(moves) or "none", "; ".join(drift) or "none"


def tau(a: float) -> float:
    return float("nan") if a >= 1 else float(-1 / np.log(1 - a))


def vensim_measures() -> tuple[str, str, str, list]:
    """Measure rows of the Vensim mobility input (mob_inp10.xlsx) and the time settings of the .mdl files."""
    ws = openpyxl.load_workbook(ROOT / "mob_inp10.xlsx", data_only=True)["mob_inp"]
    rows = [r for r in ws.iter_rows(values_only=True)]
    head = next(r for r in rows if r[1] == "SimYear")
    first = next(i for i, v in enumerate(head) if isinstance(v, int | float))
    years = [int(v) for v in head[first:] if v is not None]
    out = []
    for r in rows:
        name = str(r[1] or "")
        if name.startswith("TR ") and name not in ("TR CarCostsPerKmFuel", "TR CarCostsPerKmEV"):
            vals = r[first : first + len(years)]
            out.append({"Vensim input": name, **{str(y): float(v) for y, v in zip(years, vals, strict=True)}})
    table = md(pd.DataFrame(out), {str(y): "{:g}" for y in years})
    times = []
    for f in (
        "Submodel_Mobility_v10.mdl",
        "Knowing_Energy_submodel_simplified_fin.mdl",
        "Submodel_EnergySupply_v4.mdl",
        "Submodel_MicroClimate_v4.mdl",
        "LULC_Submodel_012026.mdl",
    ):
        text = (ROOT / f).read_bytes().decode("utf-8", "replace")
        start = re.search(r"INITIAL TIME\s*=\s*(\d+)", text).group(1)
        times.append(
            {
                "model": f"`{f}`",
                "INITIAL TIME": start,
                "stocks (INTEG)": text.count("INTEG"),
                "data series (:INTERPOLATE:)": text.count(":INTERPOLATE:"),
                "GET XLS LOOKUPS": text.count("GET XLS LOOKUPS"),
                "SMOOTH": len(re.findall(r"\bSMOOTH", text)),
                "DELAY FIXED": text.count("DELAY FIXED"),
            }
        )
    mob = (ROOT / "Submodel_Mobility_v10.mdl").read_bytes().decode("utf-8", "replace")
    elast = re.search(r"TR ModeChangeElasticity=\s*([\d.]+)", mob).group(1)
    return table, md(pd.DataFrame(times)), elast, years


# ---- figures ----------------------------------------------------------------------------------------------------


def plot(city: str, trajs: dict) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for v, lab in VARIANTS.items():
        if (city, v) not in trajs or v == "c2_alone":
            continue
        t = trajs[(city, v)]["pi1"]
        ls = {"current": "-", "c2": "-", "control": ":"}.get(v, "--")
        for ax, col in zip(axes, ("car_driver_share_pct", "total_emissions_kt"), strict=True):
            ax.plot(t.index, t[col], ls, color=COLOURS[v], lw=1.4, label=lab)
    axes[0].set_ylabel("car-driver pkm share (%)")
    axes[1].set_ylabel("total emissions (kt CO2)")
    for ax in axes:
        ax.set_xlim(2019, 2050)
        ax.grid(alpha=0.3)
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle(f"{NAMES[city]}, PI = 1", fontsize=10)
    fig.tight_layout()
    FIG_DIR.mkdir(exist_ok=True)
    out = FIG_DIR / f"smoothing_{city}.png"
    fig.savefig(out, dpi=150, metadata={"Software": None})
    plt.close(fig)
    return out


# ---- report -----------------------------------------------------------------------------------------------------


def commit() -> str:
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def report(df: pd.DataFrame, trajs: dict, refits: dict) -> str:
    meta = refits["_meta"]
    vtable, ttable, elast, vyears = vensim_measures()
    rtable, moved, drift = refit_table(refits)
    figs = [plot(c, trajs) for c in [*ABM_CITIES, "granollers"]]
    parts = [
        "# Smoothing of the trajectories",
        f"Generated by `scripts/make_smoothing_report.py` at commit `{commit()}` from `docs/smoothing_refits.json` "
        f"(`scripts/refit_smoothing.py`, `{meta['function']}`, regsim commit `{meta['regsim_commit']}`). Pkm method "
        f"`{ct.PKM_METHOD}`. All metrics in `docs/smoothing_metrics.csv`. The study runs from the configuration "
        "before the decision of 11 December 2026 (`PRE_DECISION` in `scripts/refit_smoothing.py`), so it reproduces "
        "the basis of that decision.",
        "**Decision (11 December 2026):** adjustment rate at most 0.5, as recommended below: Tallinn and South "
        "Westphalia with the adjustment rate alone, Naples with the joint refit `c2`; C1 stays off (`interpolation` "
        "`linear`). The current transport parameters are in `docs/calibration.md`.",
        "## Variants",
        "- **(i) current**: the configuration before the decision.\n"
        '- **(ii) C1**: keyframe trajectories interpolated with PCHIP (`CityConfig.interpolation = "pchip"`, '
        "`interpolation.py`): measure series of the transport, energy, supply, land-use, flooding and heat-health "
        "levers, `grid_emission_factor`, MAED-City BAU and CETS rows and their overrides, IESopt capacities, PALM-4U "
        "land-cover states, EV curves, fuel-efficiency and blending series, CDD and HDD paths. Values at the keyframe "
        "years are unchanged; series with two keyframes (the IESopt capacities 2019/2050) stay linear. Response curves "
        "and the tempo remapping of a trajectory stay linear.\n"
        "- **control refit**: the same joint refit with the adjustment rate bounded to 0.02 to 1.0, the bounds of "
        "the configured fit; the reference for (iii) and (iv).\n"
        "- **(iii) C2**: transport parameters of the joint refit with the adjustment rate bounded to 0.02 to 0.5, "
        "interpolation linear.\n"
        "- **adjustment 0.5 alone**: the configuration with the adjustment rate set to at most 0.5 and all other "
        "parameters unchanged (the one-at-a-time check of the paper session).\n"
        "- **(iv) C1 + C2**: the joint refit with the adjustment rate bounded to 0.02 to 0.5, run under PCHIP.\n\n"
        "Granollers has no ABM light targets (its transport parameters come from the transfer rule, D55) and is "
        "shown for (i) and (ii).\n\n"
        "Kink measure: largest absolute second difference of the annual series, with the centre year.",
        "## C1: interpolation of keyframe inputs",
        "Change of the cumulative emissions 2019-2050 by component. PCHIP follows the curvature of the keyframes: "
        "where a series falls steeply first and flattens later (the grid emission factors), it lies below the linear "
        "segments, so the electricity emissions drop although the keyframe values are unchanged.",
        c1_components(),
        "Change of every metric from (i) to (ii):",
        c1_changes(df[df.variant.isin(["current", "c1"])]),
        "## C2: inertia of the mode choice",
        "Joint refit with `recalibrate_joint` from the configured values, default bounds and weights except the "
        "adjustment rate. The control fit uses the bounds of the configured fit (adjustment 0.02 to 1.0) and checks "
        "that the objective reproduces the configuration. Time constant of the partial adjustment: -1/ln(1 - a) "
        "years (a = 1: immediate). Literature basis of the bound a <= 0.5: `docs/calibration.md`, section "
        "\"Adjustment rate\".",
        rtable,
        f"Parameters other than the adjustment rate that move by more than {100 * TOL_MOVE:.0f} % from the control "
        f"fit to C2 or C1 + C2: {moved}.",
        f"The control fit itself moves away from the configuration by more than {100 * TOL_MOVE:.0f} % in: {drift}. "
        "In Naples the logit scale and the lever factors move together (only their products are identified; section "
        '"Identifiability" of `docs/calibration.md`). In South Westphalia road pricing and cycling were refitted '
        "alone after the joint fit, so the configuration is not a joint optimum; the refits hold these two factors and "
        "the logit scale at their configured values (`HELD`, `SCALE_HELD` in `scripts/refit_smoothing.py`). The "
        "effect of the bound on the adjustment rate is therefore read from the control fit to C2, not from the "
        "configuration to C2.",
        "## C3: start of the measures in the Vensim models",
        f"Measure inputs of the Vensim mobility model (`mob_inp10.xlsx`, sheet `mob_inp`; read as `:INTERPOLATE:` "
        f"data, i.e. linear between the years {', '.join(map(str, vyears))}):",
        vtable,
        "Time settings and smoothing elements of the Vensim models:",
        ttable,
        f"The measures start in {vyears[1]} with their full slope towards {vyears[2]}, as in the Python port; there is "
        f"no delayed or slow start. The Vensim mobility model runs from {vyears[0]} with the measures at their "
        f"{vyears[1]} values, and carries the trips as stocks (`INTEG`) with a mode-change flow "
        f"`TR ModeChangeElasticity` ({elast} per EUR and year) x cost difference x trips: a measure ramp is "
        "integrated, so the mode shares leave 2019 without a kink. The Python port replaces this flow by the "
        "partial adjustment to a pivot-point logit (D51); with an adjustment rate of 1.0 the shares follow the "
        "ramp at once, so the kink of the ramp in 2019/2020 shows in the car-driver share.",
        "## C4: comparison",
    ]
    for city, fig in zip([*ABM_CITIES, "granollers"], figs, strict=True):
        parts += [f"### {NAMES[city]}", comparison(df, city), f"![{NAMES[city]}](figures/{fig.name})"]
    parts += ["## Summary and recommendation", recommendation(df)]
    return "\n\n".join(parts) + "\n"


def recommendation(df: pd.DataFrame) -> str:
    """Summary of the comparison and the recommendation for the decision (C5); every number from ``df``."""
    d = df.set_index(["city", "variant"])

    def v(city, var, k):
        return float(d.loc[(city, var), k])

    def kink(city, var):
        return v(city, var, "kink_car_driver_share_pi1")

    t, n, w, g = "tallinn", "naples", "south_westphalia", "granollers"
    best = {c: min(("c2", "c2_alone"), key=lambda x, c=c: v(c, x, "pathway_rmse_pp")) for c in ABM_CITIES}
    cum = {
        c: 100 * (v(c, best[c], "cumulative_emissions_pi1_Mt") / v(c, "current", "cumulative_emissions_pi1_Mt") - 1)
        for c in ABM_CITIES
    }
    c1cum = {
        c: 100 * (v(c, "c1", "cumulative_emissions_pi1_Mt") / v(c, "current", "cumulative_emissions_pi1_Mt") - 1)
        for c in [*ABM_CITIES, g]
    }
    choice = "; ".join(
        f"{NAMES[c]}: {VARIANTS[best[c]]} (pathway / single-measure RMSE {v(c, best[c], 'pathway_rmse_pp'):.2f} / "
        f"{v(c, best[c], 'effect_rmse_pp'):.2f} pp against {v(c, 'current', 'pathway_rmse_pp'):.2f} / "
        f"{v(c, 'current', 'effect_rmse_pp'):.2f} pp now; kink {kink(c, 'current'):.3f} -> {kink(c, best[c]):.3f} pp)"
        for c in ABM_CITIES
    )
    text = [
        f"1. **C2, adjustment rate at most {ADJUSTMENT_MAX:g} (time constant {tau(ADJUSTMENT_MAX):.2f} years).** It "
        "lowers the largest kink of the car-driver share at PI = 1, in 2020 in every city, against the control "
        f"refit: Tallinn {kink(t, 'control'):.3f} -> {kink(t, 'c2'):.3f} pp, Naples {kink(n, 'control'):.3f} -> "
        f"{kink(n, 'c2'):.3f} pp, South Westphalia {kink(w, 'control'):.3f} -> {kink(w, 'c2'):.3f} pp. The fit "
        f"changes little against the control refit (pathway RMSE Tallinn {v(t, 'control', 'pathway_rmse_pp'):.2f} -> "
        f"{v(t, 'c2', 'pathway_rmse_pp'):.2f}, Naples {v(n, 'control', 'pathway_rmse_pp'):.2f} -> "
        f"{v(n, 'c2', 'pathway_rmse_pp'):.2f}, South Westphalia {v(w, 'control', 'pathway_rmse_pp'):.2f} -> "
        f"{v(w, 'c2', 'pathway_rmse_pp'):.2f} pp), and with the parameter sets below the cumulative emissions "
        "change by "
        f"{min(cum.values()):+.2f} to {max(cum.values()):+.2f} %. It corresponds to the stocks of the Vensim mobility "
        "model (C3). Recommended. Parameter set per city, by the lower pathway RMSE of the repository metrics: "
        f"{choice}. In South Westphalia the joint refit does not reach the configured state (control refit "
        f"{v(w, 'control', 'pathway_rmse_pp'):.2f} pp against {v(w, 'current', 'pathway_rmse_pp'):.2f} pp), so "
        "setting the adjustment rate alone keeps the two single refits. Granollers takes the mean adjustment rate of "
        "the donors (transfer rule, D55) and would follow.",
        "2. **C1, PCHIP.** It removes the kinks of the emissions at the keyframe years (largest kink at PI = 1: "
        "Tallinn "
        f"{v(t, 'current', 'kink_emissions_pi1'):.1f} -> {v(t, 'c1', 'kink_emissions_pi1'):.1f} kt, South Westphalia "
        f"{v(w, 'current', 'kink_emissions_pi1'):.1f} -> {v(w, 'c1', 'kink_emissions_pi1'):.1f} kt, Granollers "
        f"{v(g, 'current', 'kink_emissions_pi1'):.1f} -> {v(g, 'c1', 'kink_emissions_pi1'):.1f} kt) but does not "
        f"remove the 2020 kink of the car-driver share in Tallinn ({kink(t, 'current'):.3f} -> {kink(t, 'c1'):.3f} "
        "pp), which comes from the start of the measures. It also changes the cumulative emissions at PI = 1 by "
        f"{min(c1cum.values()):+.1f} to {max(c1cum.values()):+.1f} %, mainly through the grid emission factors "
        "(table in C1): the path between the keyframes is an assumption, and PCHIP assumes a faster early "
        "decarbonisation than the linear segments. Not recommended as default for the paper results unless that "
        "path is wanted; if it is, the published cumulative emissions change accordingly.",
        "3. **C1 + C2** gives the smallest kinks of the car-driver share in Naples and South Westphalia and carries "
        "the emission changes of C1.",
    ]
    return summary(df) + "\n\n" + "\n".join(text)


def main() -> int:
    refits = load_refits()
    df, trajs = run_all(refits)
    df.to_csv(OUT_CSV, index=False, float_format="%.6g")
    OUT_MD.write_text(report(df, trajs, refits))
    print(f"-> {OUT_MD.relative_to(ROOT)}, {OUT_CSV.relative_to(ROOT)}, {FIG_DIR.relative_to(ROOT)}/smoothing_*.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
