"""
make_paper_figures.py

Figures 1-5 of the paper (draft v5, 11 December 2026) from the CSV files of scripts/make_paper_results.py.
Writes paper/figures/fig1..fig5 as PNG (300 dpi) and PDF.

    python scripts/make_paper_figures.py [--data paper] [--out paper/figures]

Paper figure -> data file:
    Fig. 1  fig1_framework                  framework diagram (no data)
    Fig. 2  fig2_tallinn_microclimate       fig4_tallinn_microclimate.csv; PALM-4U targets (calibration_targets.PALM_DT)
    Fig. 3  fig3_tallinn_transport          fig5_tallinn_interventions.csv, fig5_tallinn_car_share.csv; ABM light
                                            pathway shares (abm_base_year/abm_light_tallinn.csv)
    Fig. 4  fig4_tallinn_energy_emissions   fig6_tallinn_energy_demand.csv, fig6_tallinn_emissions.csv
    Fig. 5  fig5_granollers_transfer        granollers_emissions_band.csv, fig8b_granollers_car_share.csv
            fig5_granollers_transfer_alt_a..c   the same with the 10-90 % band of a transfer-band variant
                                                (docs/transfer_band.md) in place of the D69 band
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibration_targets as ct  # noqa: E402

MM = 1 / 25.4
OI = ["#000000", "#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7", "#999999"]  # Okabe-Ito
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "lines.linewidth": 1.3,
        "savefig.dpi": 300,
        "legend.frameon": False,
    }
)

FILES = [
    "fig1_framework",
    "fig2_tallinn_microclimate",
    "fig3_tallinn_transport",
    "fig4_tallinn_energy_emissions",
    "fig5_granollers_transfer",
]
PALM = ct.PALM_DT  # PALM-4U hot-day temperature change of the pathway against 2019 (K)


def abm_car_share(city: str = "tallinn") -> dict[str, dict[int, float]]:
    """Car (driver + passenger) pkm share (%) of the ABM light reference and all-measures scenarios, base year
    included in both."""
    d = ct.abm(city)
    car = ct.GROUPS["car (driver + passenger)"]
    out: dict[str, dict[int, float]] = {"reference": {}, "all measures": {}}
    for (year, measure), g in d.groupby(["year", "measure"]):
        share = 100 * float(ct._shares(g).reindex(car).fillna(0).sum())
        if measure == "baseyear":
            out["reference"][year] = out["all measures"][year] = share
        elif measure in ("reference", "all_measures"):
            out[measure.replace("_", " ")][year] = share
    return {k: dict(sorted(v.items())) for k, v in out.items()}


def save(fig, out, name):
    fig.savefig(os.path.join(out, name + ".png"), bbox_inches="tight")
    fig.savefig(os.path.join(out, name + ".pdf"), bbox_inches="tight", metadata={"CreationDate": None})  # reproducible
    plt.close(fig)


def panel(ax, s, x=-0.14):
    ax.text(x, 1.04, s, transform=ax.transAxes, fontweight="bold", fontsize=9)


def fig1(out):
    fig, ax = plt.subplots(figsize=(190 * MM, 120 * MM))
    ax.set_xlim(0, 190)
    ax.set_ylim(0, 120)
    ax.axis("off")
    sdc = "#e8f1fa"

    def box(x, y, w, h, t, fc="white", ec="k", ls="-", fs=7.2, bold=False):
        ax.add_patch(
            FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fc, ec=ec, lw=0.8, ls=ls)
        )
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else None)

    def arr(x1, y1, x2, y2, c="k", ls="-"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=7, color=c, lw=0.9, ls=ls))

    def lbl(x, y, t, fs=6.2, c="0.25"):
        ax.text(x, y, t, fontsize=fs, ha="left", va="center", color=c)

    ax.text(20, 117, "Domain models (DMs),\nrun independently", ha="center", va="top", fontsize=7.5, fontweight="bold")
    ax.text(
        97,
        117,
        "SD model: one Python code base,\nregion defined by its configuration",
        ha="center",
        va="top",
        fontsize=7.5,
        fontweight="bold",
    )
    ax.text(170, 117, "Outputs 2019–2050", ha="center", va="top", fontsize=7.5, fontweight="bold")
    ax.add_patch(
        FancyBboxPatch((61, 2), 72, 98, boxstyle="round,pad=0.5,rounding_size=2", fc="#f4f4f4", ec="0.6", lw=0.6)
    )
    box(70, 91, 40, 7, "Policy levers (class 3):\nPI × implementation series", fc="#fff3d6", ec=OI[1], fs=6.4)
    X, W = 70, 40
    rows = {"mc": 78, "tr": 63, "ed": 48, "es": 33, "lu": 18, "fl": 4}
    names = {
        "mc": "Microclimate",
        "tr": "Transport",
        "ed": "Energy demand",
        "es": "Energy supply,\nemissions",
        "lu": "Land use",
        "fl": "Flooding\n(optional module)",
    }
    for k, y in rows.items():
        box(X, y, W, 8, names[k], fc=sdc, ec=OI[5], ls="--" if k == "fl" else "-", bold=True, fs=6.9)
    dms = {
        "PALM-4U": (78, "mc"),
        "Coping Behaviour\nModel": (64.5, "tr"),
        "ABM light": (55, "tr"),
        "MAED-City": (46, "ed"),
        "IESopt": (33, "es"),
        "CLUMondo": (18, "lu"),
        "SFINCS;\nInfoWorks ICM": (4, "fl"),
    }
    targets = {"PALM-4U", "ABM light", "MAED-City"}
    for t, (y, k) in dms.items():
        box(5, y, 30, 8, t, fc="white", ec="0.3", fs=6.8)
        ys = rows[k]
        if t.startswith("Coping"):
            arr(35.8, y + 4.0, 69.2, ys + 6.6, c=OI[5])
        elif t == "ABM light":
            arr(35.8, y + 5.2, 69.2, ys + 3.6, c=OI[5])
        else:
            arr(35.8, y + 5.2, 69.2, ys + 5.4, c=OI[5])
        if t in targets:
            arr(69.2, ys + (1.4 if t == "ABM light" else 2.2), 35.8, y + 2.4, c=OI[6], ls=(0, (3, 2)))
    cx = X + W / 2
    for a, b, t in [
        ("mc", "tr", "CDD"),
        ("tr", "ed", "passenger-km,\nEV share"),
        ("ed", "es", "electricity and\nheat demand"),
        ("es", "lu", "new wind\nturbines"),
    ]:
        arr(cx, rows[a] - 0.6, cx, rows[b] + 8.6)
        lbl(cx + 1.5, (rows[a] + rows[b] + 8) / 2, t, fs=6)
    ax.add_patch(
        FancyArrowPatch(
            (X + W + 0.6, rows["mc"] + 3),
            (X + W + 0.6, rows["ed"] + 5),
            arrowstyle="-|>",
            mutation_scale=7,
            color="k",
            lw=0.9,
            connectionstyle="arc3,rad=-0.55",
        )
    )
    lbl(X + W + 9.5, rows["tr"] + 10.5, "CDD", fs=6)
    arr(cx, 90.6, cx, 86.6, c=OI[1])
    outs = {
        "tr": "modal split,\npassenger-km",
        "ed": "final energy by\nsector and carrier",
        "es": "CO$_2$ emissions\n(five contributions)",
        "lu": "carbon sink\n(LULUCF)",
        "fl": "flooded area,\ndamage",
    }
    for k, t in outs.items():
        y = rows[k]
        box(150, y, 36, 8, t, fc="white", ec="0.3", fs=6.5)
        arr(X + W + 0.6, y + 4, 149.2, y + 4)
    ax.plot([5, 12], [103, 103], color=OI[5], lw=1)
    lbl(13, 103, "common input (class 1)", fs=6.3, c="k")
    ax.plot([5, 12], [99, 99], color=OI[6], lw=1, ls=(0, (3, 2)))
    lbl(13, 99, "calibration target (fits class 2)", fs=6.3, c="k")
    save(fig, out, "fig1_framework")


def fig2(data, out):
    mc = pd.read_csv(os.path.join(data, "fig4_tallinn_microclimate.csv"))
    fc = {"Sealed area percentage": OI[6], "Buildings height": OI[8], "Young Trees": OI[3], "Mature Trees": OI[5]}
    fn = {
        "Sealed area percentage": "sealed area",
        "Buildings height": "building volume",
        "Young Trees": "young trees",
        "Mature Trees": "mature trees",
    }
    fig, axs = plt.subplots(1, 2, figsize=(190 * MM, 72 * MM), sharey=True)
    for ax, o, t, lab in zip(
        axs, ["tmax", "tmin"], ["Maximum temperature, hot day", "Minimum temperature, hot day"], "ab"
    ):
        s = mc[(mc.output == o) & (mc.scenario == "PI = 1")]
        for f, c in fc.items():
            d = s[s.feature == f]
            ax.plot(d.year, d.dT_K, color=c, lw=1.1, ls=(0, (1, 1)) if f == "Buildings height" else "-", label=fn[f])
        d = s[s.feature == "total"]
        ax.plot(d.year, d.dT_K, color="k", lw=1.8, label="total, pathway")
        b = mc[(mc.output == o) & (mc.scenario == "BAU") & (mc.feature == "total")]
        ax.plot(b.year, b.dT_K, color="k", lw=1.1, ls="--", label="total, BAU")
        ax.plot(
            list(PALM[o]),
            list(PALM[o].values()),
            "o",
            mfc="white",
            mec="k",
            ms=4.5,
            mew=1,
            label="PALM-4U, pathway",
            zorder=5,
            clip_on=False,
        )
        ax.axhline(0, color="0.75", lw=0.5)
        ax.set_title(t, loc="left")
        ax.set_xlim(2019, 2050.5)
        panel(ax, lab)
        ax.yaxis.set_major_locator(mticker.MultipleLocator(0.05))
        ax.yaxis.set_minor_locator(mticker.MultipleLocator(0.025))
        ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.2f"))
    axs[0].set_ylabel("Change against 2019 (K)")
    h, lb = axs[0].get_legend_handles_labels()
    fig.legend(h, lb, loc="lower center", ncol=7, bbox_to_anchor=(0.5, -0.04), fontsize=7)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, out, "fig2_tallinn_microclimate")


def fig3(data, out):
    iv = pd.read_csv(os.path.join(data, "fig5_tallinn_interventions.csv"))
    cs = pd.read_csv(os.path.join(data, "fig5_tallinn_car_share.csv"))
    names = {
        "area_toll": "area toll",
        "road_pricing": "road pricing",
        "parking": "parking",
        "capacity": "traffic calming",
        "pt_traveltime": "PT travel time",
        "cycling": "cycling",
        "car_passenger": "car occupancy",
        "distance": "15-minute city",
        "ev": "EV fleet share",
    }
    abm_tallinn = abm_car_share("tallinn")
    fig, axs = plt.subplots(1, 2, figsize=(190 * MM, 72 * MM), gridspec_kw={"width_ratios": [0.85, 1]})
    ax = axs[0]
    yrs, rows, labs = [2030, 2040, 2050], [], []
    for lv, g in iv.groupby("lever", sort=False):
        g = g.set_index("year").value_pi1
        rows.append([100 * (g.loc[y] - g.loc[2019]) / (g.loc[2050] - g.loc[2019]) for y in yrs])
        labs.append(names.get(lv, lv))
    m = np.array(rows)
    ax.imshow(m, cmap="Greys", vmin=0, vmax=130, aspect="auto")
    for i in range(m.shape[0]):
        for j in range(3):
            ax.text(
                j, i, f"{m[i, j]:.0f}", ha="center", va="center", fontsize=7, color="white" if m[i, j] > 70 else "black"
            )
    ax.set_xticks(range(3), yrs)
    ax.set_yticks(range(len(labs)), labs)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Implementation of the measures\n(% of the 2050 level, pathway)", loc="left")
    panel(ax, "a", x=-0.55)
    ax = axs[1]
    for sc, c, ls in [("BAU", OI[0], "--"), ("PI = 1", OI[6], "-")]:
        d = cs[cs.scenario == sc]
        ax.plot(
            d.year,
            d.car_driver_and_passenger_pct,
            color=c,
            ls=ls,
            label="SD model, " + ("BAU" if sc == "BAU" else "pathway"),
        )
    for k, mk, c in [("reference", "s", OI[0]), ("all measures", "o", OI[6])]:
        ax.plot(
            list(abm_tallinn[k]),
            list(abm_tallinn[k].values()),
            mk,
            mfc="white",
            mec=c,
            ms=4.5,
            label="ABM light, " + k,
            clip_on=False,
            zorder=5,
        )
    ax.set_ylabel("Car share of passenger-km (%)")
    ax.set_title("Car (driver and passenger)", loc="left")
    ax.set_xlim(2019, 2050.5)
    ax.set_ylim(20, 60)
    ax.legend(loc="lower left")
    panel(ax, "b")
    fig.tight_layout(w_pad=2)
    save(fig, out, "fig3_tallinn_transport")


def fig4(data, out):
    ed = pd.read_csv(os.path.join(data, "fig6_tallinn_energy_demand.csv"))
    em = pd.read_csv(os.path.join(data, "fig6_tallinn_emissions.csv"))
    cmap = {
        "fossil": "fossil fuels",
        "electric": "electricity",
        "dh": "district heat",
        "biomass": "biomass",
        "solar": "other renewables",
        "biofuel": "other renewables",
        "h2": "hydrogen",
        "other": "other / not specified",
        "not specified": "other / not specified",
    }
    order = [
        "fossil fuels",
        "electricity",
        "district heat",
        "biomass",
        "other renewables",
        "hydrogen",
        "other / not specified",
    ]
    ccol = {
        "fossil fuels": "#7f7f7f",
        "electricity": OI[5],
        "district heat": OI[6],
        "biomass": OI[3],
        "other renewables": OI[4],
        "hydrogen": OI[7],
        "other / not specified": "#d9d9d9",
    }
    ed["c"] = ed.carrier.map(cmap)
    p = (
        ed[ed.scenario == "PI = 1"]
        .pivot_table(index="year", columns="c", values="GWh", aggfunc="sum")
        .reindex(columns=[o for o in order if o in set(ed.c)])
        .fillna(0)
    )
    bt = ed[ed.scenario == "BAU"].groupby("year").GWh.sum() / 1000
    corder = [
        "grid import",
        "transport fuels",
        "building and industry fuels",
        "fossil district heat",
        "local fossil power",
    ]
    ecol = {
        "grid import": OI[5],
        "transport fuels": OI[1],
        "building and industry fuels": "#7f7f7f",
        "fossil district heat": OI[6],
        "local fossil power": "#444444",
    }
    q = (
        em[(em.scenario == "PI = 1") & (em.contribution != "total")]
        .pivot_table(index="year", columns="contribution", values="kt")
        .reindex(columns=corder)
    )
    bem = em[(em.scenario == "BAU") & (em.contribution == "total")]
    fig, axs = plt.subplots(1, 3, figsize=(190 * MM, 82 * MM))
    leg = dict(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=6.3)
    ax = axs[0]
    ax.stackplot(p.index, (p / 1000).T.values, colors=[ccol[c] for c in p.columns], labels=list(p.columns), lw=0)
    ax.plot(bt.index, bt.values, "k--", lw=1.2, label="total, BAU")
    ax.set_ylabel("Final energy (TWh)")
    ax.set_title("Final energy by carrier, pathway", loc="left")
    ax.set_xlim(2019, 2050)
    panel(ax, "a")
    ax.legend(**leg)
    ax = axs[1]
    ax.stackplot(q.index, (q / 1000).T.values, colors=[ecol[c] for c in corder], labels=corder, lw=0)
    ax.plot(bem.year, bem.kt / 1000, "k--", lw=1.2, label="total, BAU")
    ax.set_ylabel("Emissions (Mt CO$_2$)")
    ax.set_title("Emissions by contribution, pathway", loc="left")
    ax.set_xlim(2019, 2050)
    panel(ax, "b")
    ax.legend(**leg)
    ax = axs[2]
    for sc, c, ls in [("BAU", "k", "--"), ("PI = 1", OI[6], "-")]:
        d = em[(em.scenario == sc) & (em.contribution == "total")]
        ax.plot(d.year, d.cumulative_Mt, color=c, ls=ls, label="BAU" if sc == "BAU" else "pathway")
        ax.annotate(
            f"{d.cumulative_Mt.iloc[-1]:.1f} Mt",
            (2050, d.cumulative_Mt.iloc[-1]),
            xytext=(-3, 4),
            textcoords="offset points",
            ha="right",
            fontsize=7,
            color=c,
        )
    ax.set_ylabel("Cumulative emissions (Mt CO$_2$)")
    ax.set_title("Cumulative emissions", loc="left")
    ax.set_xlim(2019, 2050)
    ax.set_ylim(0, 52)
    panel(ax, "c")
    ax.legend(**leg)
    fig.tight_layout(w_pad=1.5)
    save(fig, out, "fig4_tallinn_energy_emissions")


def fig5(data, out):
    """Granollers transfer: emissions (a) and car-driver share (b), BAU and pathway, with the D69 transfer band."""
    g = pd.read_csv(os.path.join(data, "granollers_emissions_band.csv"))
    cs = pd.read_csv(os.path.join(data, "fig8b_granollers_car_share.csv"))
    orange = OI[6]

    def ser(v, pi, col):
        d = g[(g.variant == v) & (g.pi == pi)].sort_values("year")
        return d.year.values, d[col].values

    fig, axs = plt.subplots(1, 2, figsize=(190 * MM, 74 * MM))
    ax = axs[0]
    y, b = ser("current", 0.0, "total")
    ax.plot(y, b, "k--", label="BAU, total")
    y, tb = ser("current", 0.0, "transport")
    ax.plot(y, tb, "k:", label="BAU, transport")
    y, w = ser("weak", 1.0, "total")
    _, s = ser("strong", 1.0, "total")
    ax.fill_between(y, s, w, color=orange, alpha=0.25, lw=0, label="transfer band")
    y, c = ser("current", 1.0, "total")
    ax.plot(y, c, color=orange, label="pathway, total")
    y, tw = ser("weak", 1.0, "transport")
    _, ts = ser("strong", 1.0, "transport")
    ax.fill_between(y, ts, tw, color=orange, alpha=0.25, lw=0)
    y, t = ser("current", 1.0, "transport")
    ax.plot(y, t, color=orange, ls=":", label="pathway, transport")
    ax.set_ylabel("Emissions (kt CO$_2$)")
    ax.set_xlim(2019, 2050)
    ax.set_ylim(0, 330)
    ax.set_title("Emissions", loc="left")
    panel(ax, "a")

    ax = axs[1]
    pick = {
        k: cs[cs.variant.str.contains(p)]
        for k, p in [("cur", "similarity"), ("weak", "weak end"), ("strong", "strong end")]
    }
    d = pick["cur"][pick["cur"].scenario == "BAU"]
    ax.plot(d.year, d.car_driver_pct, "k--")
    dw = pick["weak"][pick["weak"].scenario == "PI = 1"].set_index("year").car_driver_pct
    ds = pick["strong"][pick["strong"].scenario == "PI = 1"].set_index("year").car_driver_pct
    ax.fill_between(dw.index, ds.values, dw.values, color=orange, alpha=0.25, lw=0)
    d = pick["cur"][pick["cur"].scenario == "PI = 1"]
    ax.plot(d.year, d.car_driver_pct, color=orange)
    ax.set_ylabel("Car-driver share of passenger-km (%)")
    ax.set_xlim(2019, 2050)
    ax.set_ylim(25, 62)
    ax.set_title("Car-driver share", loc="left")
    panel(ax, "b")

    h, lab = axs[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.03), fontsize=7)
    fig.tight_layout(rect=(0, 0.07, 1, 1), w_pad=2)
    save(fig, out, "fig5_granollers_transfer")


ALT_VARIANTS = {  # file suffix: (variant in the CSV files, legend label)
    "a": ("(a) independent", "10-90 % band, independent ratios"),
    "b": ("(b) common factor", "10-90 % band, common ratio"),
    "c": ("(c) Tallinn-Naples pairs", "10-90 % band, Tallinn-Naples ratios"),
}
ALT_FILES = [f"fig5_granollers_transfer_alt_{k}" for k in ALT_VARIANTS]


def fig5_alt(data, out, key):
    """Figure 5 with the 10-90 % band of one transfer-band variant of docs/transfer_band.md shaded, its median dashed
    and the D69 ends as thin lines."""
    variant, label = ALT_VARIANTS[key]
    g = pd.read_csv(os.path.join(data, "granollers_emissions_band.csv"))
    cs = pd.read_csv(os.path.join(data, "fig8b_granollers_car_share.csv"))
    orange = OI[6]

    def ser(v, pi, col):
        d = g[(g.variant == v) & (g.pi == pi)].sort_values("year")
        return d.year.values, d[col].values

    def car(v, scen):
        d = cs[(cs.variant == v) & (cs.scenario == scen)].sort_values("year")
        return d.year.values, d.car_driver_pct.values

    fig, axs = plt.subplots(1, 2, figsize=(190 * MM, 74 * MM))
    ax = axs[0]
    y, b = ser("current", 0.0, "total")
    ax.plot(y, b, "k--", label="BAU, total")
    y, tb = ser("current", 0.0, "transport")
    ax.plot(y, tb, "k:", label="BAU, transport")
    for col in ("total", "transport"):
        y, lo = ser(f"{key}_q10", 1.0, col)
        _, hi = ser(f"{key}_q90", 1.0, col)
        ax.fill_between(y, lo, hi, color=orange, alpha=0.25, lw=0, label=label if col == "total" else None)
        for e in ("weak", "strong"):
            y, v = ser(e, 1.0, col)
            ax.plot(y, v, color=orange, lw=0.5, label="D69 ends" if (col, e) == ("total", "weak") else None)
    y, c = ser("current", 1.0, "total")
    ax.plot(y, c, color=orange, label="pathway, total")
    y, t = ser("current", 1.0, "transport")
    ax.plot(y, t, color=orange, ls=":", label="pathway, transport")
    ax.set_ylabel("Emissions (kt CO$_2$)")
    ax.set_xlim(2019, 2050)
    ax.set_ylim(0, 330)
    ax.set_title("Emissions", loc="left")
    panel(ax, "a")

    ax = axs[1]
    cur = "transferred, similarity-weighted (D56; current configuration)"
    ax.plot(*car(cur, "BAU"), "k--")
    y, lo = car(f"transfer band {variant}, 10 % quantile", "PI = 1")
    _, hi = car(f"transfer band {variant}, 90 % quantile", "PI = 1")
    ax.fill_between(y, lo, hi, color=orange, alpha=0.25, lw=0)
    ax.plot(*car(f"transfer band {variant}, 50 % quantile", "PI = 1"), color=orange, ls="--", lw=0.9,
            label="median of the draws")
    for e in ("weak", "strong"):
        ax.plot(*car(f"transfer band (D69), {e} end", "PI = 1"), color=orange, lw=0.5)
    ax.plot(*car(cur, "PI = 1"), color=orange)
    ax.set_ylabel("Car-driver share of passenger-km (%)")
    ax.set_xlim(2019, 2050)
    ax.set_ylim(25, 62)
    ax.set_title("Car-driver share", loc="left")
    panel(ax, "b")

    h, lab = axs[0].get_legend_handles_labels()
    h2, lab2 = axs[1].get_legend_handles_labels()
    fig.legend(h + h2, lab + lab2, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.06), fontsize=7)
    fig.tight_layout(rect=(0, 0.11, 1, 1), w_pad=2)
    save(fig, out, f"fig5_granollers_transfer_alt_{key}")


def make_alternatives(
    data: str | os.PathLike = ct.ROOT / "paper", out: str | os.PathLike = ct.ROOT / "paper" / "figures"
) -> list[Path]:
    """Draw the alternatives of Figure 5 (transfer-band variants (a)-(c)); returns the files written."""
    data, out = str(data), str(out)
    os.makedirs(out, exist_ok=True)
    for k in ALT_VARIANTS:
        fig5_alt(data, out, k)
    return [Path(out) / f"{n}.{ext}" for n in ALT_FILES for ext in ("png", "pdf")]


def make_all(
    data: str | os.PathLike = ct.ROOT / "paper", out: str | os.PathLike = ct.ROOT / "paper" / "figures"
) -> list[Path]:
    """Draw Figures 1-5; returns the files written (PNG and PDF of each)."""
    data, out = str(data), str(out)
    os.makedirs(out, exist_ok=True)
    fig1(out)
    fig2(data, out)
    fig3(data, out)
    fig4(data, out)
    fig5(data, out)
    return [Path(out) / f"{n}.{ext}" for n in FILES for ext in ("png", "pdf")]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(ct.ROOT / "paper"))
    ap.add_argument("--out", default=str(ct.ROOT / "paper" / "figures"))
    a = ap.parse_args()
    for f in [*make_all(a.data, a.out), *make_alternatives(a.data, a.out)]:
        print(f.relative_to(ct.ROOT) if f.is_relative_to(ct.ROOT) else f)
