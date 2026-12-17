"""
make_paper_results.py

Writes the data behind the figures of the paper to paper/ (CSV, long format) and quick-look plots to
paper/quicklook/. Run it from a clean checkout of the tagged release; paper/README.md records the commit and
whether the working tree was clean.

    Fig. 4   fig4_tallinn_microclimate.csv     hot-day temperature change against 2019 per urban feature and total
    Fig. 5   fig5_tallinn_interventions.csv     transport intervention ramps (policy series at PI = 1)
             fig5_tallinn_car_share.csv         car pkm share, BAU and PI = 1
    Fig. 6   fig6_tallinn_energy_demand.csv     final energy by sector and carrier
             fig6_tallinn_supply.csv            electricity and district-heat supply mix
             fig6_tallinn_emissions.csv         emissions by contribution and cumulative
    Fig. 8b  fig8b_granollers_car_share.csv     car pkm share of Granollers: similarity-weighted transfer (current
                                                configuration) and Tallinn's mode-choice parameters
    -        emissions_naples.csv, emissions_south_westphalia.csv   emissions by contribution
    -        targets_naples.csv, targets_south_westphalia.csv       ABM light pathway targets against the model

Usage: python scripts/make_paper_results.py
"""

from __future__ import annotations

import copy
import dataclasses
import json
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from run_model import ROOT, get_city, run  # noqa: E402  (puts the model directory on sys.path)

import microclimate as mcm  # noqa: E402
from mobility import _interp_series  # noqa: E402
import calibration_targets as ct  # noqa: E402

OUT = ROOT / "paper"
PKM_METHOD = "centroid"
SCENARIOS = {"BAU": 0.0, "PI = 1": 1.0}
YEARS = list(range(2019, 2051))

INTERVENTIONS = {  # lever: MobilityConfig field holding its policy series (unit of the series)
    "capacity": ("policy_capacity_adaptation", "capacity factor (1 = unchanged)"),
    "parking": ("policy_parking_cost_adaptation", "multiple of the base parking cost added"),
    "area_toll": ("policy_area_toll", "toll, as in city_config.py"),
    "road_pricing": ("policy_road_pricing", "charge per km, as in city_config.py"),
    "cycling": ("cycling_resistance_reduction", "share of perceived cycling time removed"),
    "pt_traveltime": ("policy_pt_traveltime_adaptation", "PT travel-time factor (1 = unchanged)"),
    "distance": ("policy_distance_adaptation", "share of trips shortened x 10 (the model divides by 10)"),
    "car_passenger": ("policy_car_passenger_attractiveness", "attractiveness added"),
}
EMISSIONS = {"em_transport": "transport fuels", "em_other": "building and industry fuels",
             "em_elec_prod": "local fossil power", "em_elec_imp": "grid import", "em_dh": "fossil district heat"}
SUPPLY = {"power_pv": ("electricity", "PV"), "power_biomass_chp_el": ("electricity", "biomass CHP"),
          "power_waste_chp_el": ("electricity", "waste CHP"), "power_fossil": ("electricity", "fossil power"),
          "net_imported_electricity": ("electricity", "net grid import"),
          "heat_biomass_chp": ("district heat", "biomass CHP"), "heat_waste_chp": ("district heat", "waste CHP"),
          "heat_gas": ("district heat", "gas boiler"), "heat_oil": ("district heat", "oil boiler"),
          "heat_pump": ("district heat", "heat pump"), "heat_electric_boiler": ("district heat", "electric boiler")}
DEMAND = {  # column: (sector, carrier)
    **{f"hh_{u}_{c}": ("households", c) for u in ("heating", "other") for c in ("biomass", "solar", "dh", "electric", "fossil")},
    "hh_cooling_electric": ("households", "electric"),
    **{f"service_{c}": ("services", c) for c in ("electric", "dh", "fossil", "biofuel", "solar")},
    **{f"industry_{c}": ("industry", c) for c in ("electric", "dh", "fossil", "biofuel", "h2")},
    "transport_car_fossil": ("passenger transport", "fossil"), "transport_car_electric": ("passenger transport", "electric"),
    "transport_car_renewable_fuel": ("passenger transport", "biofuel"),
    "transport_pt_electric": ("passenger transport", "electric"), "transport_other": ("passenger transport", "fossil"),
    "transport_other_renewable": ("passenger transport", "biofuel"),
    "freight_fossil": ("freight", "fossil"), "freight_electric": ("freight", "electric"),
    "freight_other": ("freight", "other"),
}


def frames(city: str) -> dict[str, dict]:
    return {s: run(city, pi, PKM_METHOD) for s, pi in SCENARIOS.items()}


def long(df: pd.DataFrame, cols: dict, name: str, value: str) -> pd.DataFrame:
    d = df[list(cols)].rename(columns=cols).reset_index().melt(id_vars="year", var_name=name, value_name=value)
    return d


# --- Fig. 4 -------------------------------------------------------------------------------------------------
def tallinn_microclimate() -> pd.DataFrame:
    """Temperature change against 2019 per urban feature (linear model: the parts add up to the total)."""
    city = get_city("tallinn")
    mc = city.microclimate
    fit = mcm.calibrate(mcm.load_calibration(mc.calibration_csv))
    scale = mc.output_scale or {}
    lam = {o: v * float(scale.get(o, 1.0)) for o, v in fit.lam.items()}
    if mc.class_area_pct:
        fit = mcm.with_class_areas(fit, mc.class_area_pct)
    rows = []
    for s, pi in SCENARIOS.items():
        inten = mcm.lever_intensity(city, pi)
        delta = mcm.natural_unit_delta(fit.data, mc, pi) if mc.coupling is None else None
        uf = mcm._feature_path(fit.data, inten, delta=delta)  # [class, feature, year]
        du = np.average(uf - uf[:, :, :1], axis=0, weights=fit.data.area)  # [feature, year]
        ref = mcm.run_microclimate(city, pi)
        for o in mcm.OUTPUTS:
            parts = du * lam[o][:, None]
            total = ref[f"{o}_features"] - ref[f"{o}_features"][0]
            assert np.allclose(parts.sum(axis=0), total, atol=1e-12), "feature parts do not add up"
            for f, feat in enumerate(mcm.FEATURES):
                rows += [dict(year=y, scenario=s, output=o, feature=feat, dT_K=parts[f, i]) for i, y in enumerate(YEARS)]
            rows += [dict(year=y, scenario=s, output=o, feature="total", dT_K=total[i]) for i, y in enumerate(YEARS)]
    return pd.DataFrame(rows)


# --- Fig. 5 -------------------------------------------------------------------------------------------------
def tallinn_interventions(f: dict) -> pd.DataFrame:
    m = get_city("tallinn").mobility
    rows = []
    for lever, (field, unit) in INTERVENTIONS.items():
        series = _interp_series(getattr(m, field) or {})
        rows += [dict(year=y, lever=lever, series=field, unit=unit, value_pi1=v) for y, v in zip(YEARS, series, strict=True)]
    ev = f["PI = 1"]["mobility"]["ev_share_pct"]
    rows += [dict(year=y, lever="ev", series="ev_share_pct (model output)", unit="% of car fleet", value_pi1=ev[y])
             for y in YEARS]
    return pd.DataFrame(rows)


def car_share(f: dict) -> pd.DataFrame:
    rows = []
    for s, fr in f.items():
        m = fr["mobility"]
        drv = 100 * m[f"{PKM_METHOD}.modal_split.car"]
        tot = drv + 100 * m[f"{PKM_METHOD}.modal_split.car passenger"]
        rows += [dict(year=y, scenario=s, car_driver_pct=drv[y], car_driver_and_passenger_pct=tot[y]) for y in YEARS]
    return pd.DataFrame(rows)


def granollers_tallinn_parameters():
    """Granollers with Tallinn's calibrated logit scale, adjustment and lever factors (street greening kept off,
    as in the Granollers configuration; value of time and all city inputs of Granollers)."""
    g, t = get_city("granollers"), get_city("tallinn").mobility
    m = copy.copy(g.mobility)
    m.logit_scale, m.logit_adjustment = t.logit_scale, t.logit_adjustment
    m.lever_calibration = {**t.lever_calibration, "street_green": g.mobility.lever_calibration.get("street_green", 1.0)}
    return dataclasses.replace(g, mobility=m)


TRANSFER_BAND = ROOT / "data" / "transfer_band_granollers" / "response_band.json"


def granollers_band_end(end: str):
    """Granollers with the lever factors fitted to one end of the D69 transfer band ("weak" or "strong"); logit scale,
    adjustment and the factors outside the band as configured."""
    g = get_city("granollers")
    m = copy.copy(g.mobility)
    m.lever_calibration = {**m.lever_calibration, **json.loads(TRANSFER_BAND.read_text())[f"cal_{end}"]}
    return dataclasses.replace(g, mobility=m)


BAND_PATHS = ROOT / "data" / "transfer_band_granollers" / "band_paths.csv"
BAND_VARIANTS = {"(a) independent": "a", "(b) common factor": "b", "(c) Tallinn-Naples pairs": "c",
                 "(d) centre at the median ratio": "d"}


def band_quantile_paths() -> pd.DataFrame:
    """Pointwise 10/50/90 % quantiles of the transfer-band variants (a)-(d) of scripts/transfer_band_analysis.py
    (docs/transfer_band.md); (d) is a single run, reported as its 50 % quantile only."""
    d = pd.read_csv(BAND_PATHS)
    d = d[d.variant.isin(BAND_VARIANTS) & ((d.variant != "(d) centre at the median ratio") | (d["quantile"] == 0.5))]
    return d.assign(key=d.variant.map(BAND_VARIANTS), q=(100 * d["quantile"]).round().astype(int))


def granollers_car_share() -> pd.DataFrame:
    a = car_share(frames("granollers")).assign(variant="transferred, similarity-weighted (D56; current configuration)")
    b = car_share({s: run(granollers_tallinn_parameters(), pi, PKM_METHOD) for s, pi in SCENARIOS.items()}).assign(
        variant="Tallinn mode-choice parameters")
    ends = [car_share({s: run(granollers_band_end(e), pi, PKM_METHOD) for s, pi in SCENARIOS.items()}).assign(
        variant=f"transfer band (D69), {e} end") for e in ("weak", "strong")]
    q = band_quantile_paths()
    q = q.assign(variant="transfer band " + q.variant + ", " + q.q.astype(str) + " % quantile",
                 scenario=q.pi.map({0.0: "BAU", 1.0: "PI = 1"}))
    return pd.concat([a, b, *ends, q])[["variant", "year", "scenario", "car_driver_pct", "car_driver_and_passenger_pct"]]


def granollers_emissions_band() -> pd.DataFrame:
    """Total and transport emissions of Granollers (kt CO2) for the current configuration, the two ends of the D69
    transfer band and the quantiles of the band variants (a)-(d) (``a_q10`` etc.), BAU (pi 0) and pathway (pi 1)."""
    cities = {"current": get_city("granollers"), "weak": granollers_band_end("weak"),
              "strong": granollers_band_end("strong")}
    rows = []
    for v, c in cities.items():
        for pi in (0.0, 1.0):
            es = run(c, pi, PKM_METHOD)["energy_supply"]
            frame = {"variant": v, "pi": pi, "year": es.index, "total": es["total_emissions_kt"].values,
                     "transport": es["em_transport"].values}
            rows.append(pd.DataFrame(frame))
    q = band_quantile_paths()
    q = q.assign(variant=q.key + "_q" + q.q.astype(str))[["variant", "pi", "year", "total", "transport"]]
    return pd.concat([*rows, q], ignore_index=True)


def targets(city: str) -> pd.DataFrame:
    """ABM light pathway pkm shares (targets) against the model, by mode group (%)."""
    p = ct.pathway_table(city)
    return p.assign(target_pct=100 * p.target, model_pct=100 * p.model)[
        ["year", "scenario", "group", "target_pct", "model_pct", "error_pp"]]


# --- Fig. 6 -------------------------------------------------------------------------------------------------
def energy_demand(f: dict) -> pd.DataFrame:
    out = []
    for s, fr in f.items():
        ed = fr["energy_demand"]
        d = long(ed, {c: c for c in DEMAND}, "column", "GWh")
        d["sector"] = d["column"].map(lambda c: DEMAND[c][0])
        d["carrier"] = d["column"].map(lambda c: DEMAND[c][1])
        # industry total (manufacturing + agriculture + construction) minus the carrier rows of the CETS table
        rest = ed["total_industry"] - ed[[c for c in DEMAND if c.startswith("industry_")]].sum(axis=1)
        d = pd.concat([d, pd.DataFrame(dict(year=YEARS, column="total_industry - industry_*", GWh=rest.to_numpy(),
                                            sector="industry", carrier="not specified"))])
        d = d.groupby(["year", "sector", "carrier"], as_index=False)["GWh"].sum()
        tot = d.groupby("year")["GWh"].sum()
        assert np.allclose(tot.to_numpy(), ed["total_final_energy"].to_numpy(), rtol=1e-12), "carriers do not add up"
        out.append(d.assign(scenario=s))
    return pd.concat(out)[["year", "scenario", "sector", "carrier", "GWh"]]


def supply(f: dict) -> pd.DataFrame:
    out = []
    for s, fr in f.items():
        d = long(fr["energy_supply"], {c: c for c in SUPPLY}, "column", "GWh")
        d["system"] = d["column"].map(lambda c: SUPPLY[c][0])
        d["source"] = d["column"].map(lambda c: SUPPLY[c][1])
        out.append(d.assign(scenario=s))
    return pd.concat(out)[["year", "scenario", "system", "source", "GWh"]]


def emissions(f: dict) -> pd.DataFrame:
    out = []
    for s, fr in f.items():
        es = fr["energy_supply"]
        assert np.allclose(es[list(EMISSIONS)].sum(axis=1), es["total_emissions_kt"], rtol=1e-12)
        d = long(es, EMISSIONS, "contribution", "kt")
        d = pd.concat([d, pd.DataFrame(dict(year=YEARS, contribution="total", kt=es["total_emissions_kt"].to_numpy()))])
        d["cumulative_Mt"] = d.groupby("contribution")["kt"].cumsum() / 1000
        out.append(d.assign(scenario=s))
    return pd.concat(out)[["year", "scenario", "contribution", "kt", "cumulative_Mt"]]


# --- output ---------------------------------------------------------------------------------------------------
def git_state() -> tuple[str, str, bool]:
    def g(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    return g("rev-parse", "--short", "HEAD"), g("describe", "--tags", "--exact-match") or "none", not g(
        "status", "--porcelain", "--", ".", ":!paper")


def quicklook(data: dict[str, pd.DataFrame]) -> None:
    q = OUT / "quicklook"
    q.mkdir(exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    d = data["fig4_tallinn_microclimate"]
    for ax, o in zip(axes, mcm.OUTPUTS, strict=True):
        for feat, g in d[(d.scenario == "PI = 1") & (d.output == o)].groupby("feature"):
            ax.plot(g.year, g.dT_K, label=feat, lw=2.5 if feat == "total" else 1.2)
        ax.set_title(f"Tallinn, PI = 1: {o} change against 2019")
        ax.set_xlabel("year")
    axes[0].set_ylabel("K")
    axes[1].legend(fontsize=8)
    fig.savefig(q / "fig4_tallinn_microclimate.png", dpi=120, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    d = data["fig5_tallinn_interventions"]
    for lever, g in d[d.lever != "ev"].groupby("lever"):
        mx = g.value_pi1.abs().max()
        axes[0].plot(g.year, g.value_pi1 / mx if mx else g.value_pi1, label=lever)
    axes[0].set_title("Tallinn interventions at PI = 1 (scaled to their maximum)")
    axes[0].legend(fontsize=7)
    d = data["fig5_tallinn_car_share"]
    for s, g in d.groupby("scenario"):
        axes[1].plot(g.year, g.car_driver_and_passenger_pct, label=f"{s}, driver + passenger")
        axes[1].plot(g.year, g.car_driver_pct, ls="--", label=f"{s}, driver")
    axes[1].set_title("Tallinn car pkm share (%)")
    axes[1].legend(fontsize=8)
    fig.savefig(q / "fig5_tallinn_transport.png", dpi=120, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    d = data["fig6_tallinn_energy_demand"]
    p = d.groupby(["scenario", "year", "carrier"])["GWh"].sum().unstack()
    p.loc["PI = 1"].plot(ax=axes[0])  # lines: the CETS row of freight "other" is negative in Tallinn
    axes[0].set_title("Tallinn final energy by carrier, PI = 1 (GWh)")
    d = data["fig6_tallinn_emissions"]
    p = d[(d.scenario == "PI = 1") & (d.contribution != "total")].pivot(index="year", columns="contribution", values="kt")
    p.plot(ax=axes[1])
    axes[1].set_title("Tallinn emissions by contribution, PI = 1 (kt)")
    t = d[d.contribution == "total"]
    for s, g in t.groupby("scenario"):
        axes[2].plot(g.year, g.cumulative_Mt, label=s)
    axes[2].set_title("Tallinn cumulative emissions (Mt)")
    axes[2].legend()
    fig.savefig(q / "fig6_tallinn_energy.png", dpi=120, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    d = data["fig8b_granollers_car_share"]
    d = d[~d.variant.str.contains("quantile")]
    for (v, s), g in d.groupby(["variant", "scenario"]):
        ax.plot(g.year, g.car_driver_and_passenger_pct, label=f"{v.split(' (')[0]}, {s}")
    ax.set_title("Granollers car pkm share, driver + passenger (%)")
    ax.legend(fontsize=7)
    fig.savefig(q / "fig8b_granollers_car_share.png", dpi=120, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, name in zip(axes, ("emissions_naples", "emissions_south_westphalia"), strict=True):
        d = data[name]
        for s, g in d[d.contribution == "total"].groupby("scenario"):
            ax.plot(g.year, g.kt, label=s)
        ax.set_title(name.replace("emissions_", "").replace("_", " ").title() + ": emissions (kt)")
        ax.legend()
    fig.savefig(q / "emissions_naples_south_westphalia.png", dpi=120, bbox_inches="tight")
    plt.close(fig)


def variants_table(d: pd.DataFrame) -> str:
    """Car-driver pkm share (%) of each Fig. 8b variant at PI = 1 (BAU: all variants alike)."""
    yrs = [2019, 2030, 2040, 2050]
    p = d[(d.scenario == "PI = 1") & d.year.isin(yrs)].pivot_table(index="variant", columns="year", values="car_driver_pct", sort=False)
    bau = d[(d.scenario == "BAU") & d.year.isin(yrs)].groupby("year").car_driver_pct.first()
    lines = ["| Variant | " + " | ".join(str(y) for y in yrs) + " |", "|---|" + "---:|" * len(yrs),
             "| BAU (every variant) | " + " | ".join(f"{bau[y]:.1f}" for y in yrs) + " |"]
    lines += [f"| {v}, PI = 1 | " + " | ".join(f"{r[y]:.1f}" for y in yrs) + " |" for v, r in p.iterrows()]
    return "\n".join(lines)


def readme(commit: str, tag: str, clean: bool, fig8b: pd.DataFrame) -> str:
    return f"""# Paper results

Generated by `scripts/make_paper_results.py` (pkm method `{PKM_METHOD}`) from commit `{commit}`, tag `{tag}`,
working tree {"clean" if clean else "with uncommitted changes"}. CSV files in long format, one row per year and
category; quick-look plots in `quicklook/`. For the final figures, re-run from the tagged release.

| File | Figure | Content |
|---|---|---|
| `fig4_tallinn_microclimate.csv` | 4 | Hot-day temperature change against 2019 (K), `tmax` and `tmin`, per urban feature and total, BAU and PI = 1. The parts add up to the total (linear feature model). |
| `fig5_tallinn_interventions.csv` | 5 | Policy series of the transport interventions at PI = 1 (each in its own unit; at PI = x the model applies x times the series, scaled by the lever factor) and the EV fleet share. |
| `fig5_tallinn_car_share.csv` | 5 | Car pkm share (driver, driver + passenger), BAU and PI = 1. |
| `fig6_tallinn_energy_demand.csv` | 6 | Final energy by sector and carrier (GWh); industry carriers not given in the CETS table appear as "not specified". |
| `fig6_tallinn_supply.csv` | 6 | Electricity and district-heat supply by source (GWh). |
| `fig6_tallinn_emissions.csv` | 6 | Emissions by contribution (kt) and cumulative (Mt), BAU and PI = 1. |
| `fig8b_granollers_car_share.csv` | 8b | Car pkm share of Granollers, BAU and PI = 1, in four variants: the similarity-weighted transfer of the current configuration (Tallinn 0.73, Naples 0.27, South Westphalia 0; D56; measures of the KNOWING pathway figure), Tallinn's calibrated logit scale, adjustment and lever factors (Granollers street greening kept off, Granollers value of time), and the weak and strong ends of the D69 transfer band (section below); and the pointwise 10/50/90 % quantiles of the transfer-band variants (a)-(c) and the run (d) of `docs/transfer_band.md`. |
| `granollers_emissions_band.csv` | 5a | Total and transport emissions of Granollers (kt CO2), BAU (`pi` 0) and pathway (`pi` 1), for the current configuration and the lever factors of the weak and strong ends of the D69 transfer band; `a_q10` ... `c_q90` and `d_q50`: quantiles of the band variants of `docs/transfer_band.md`. |
| `granollers_recalibration.csv` | - | Fits of the Granollers logit to the v8 checkpoints (`scripts/fit_granollers.py`): parameters, checkpoint errors and car pkm shares per variant, with the transfer for comparison. |
| `emissions_naples.csv`, `emissions_south_westphalia.csv` | - | Emissions by contribution and cumulative, BAU and PI = 1. |
| `targets_naples.csv`, `targets_south_westphalia.csv` | - | Calibration targets: ABM light pathway pkm shares per mode group against the model (BAU = reference, PI = 1 = all measures). |
| `fig2_tallinn_class_industrial.csv` | 2 | Industrial class of Tallinn: λ x Δfeature per feature (K), without and with the output scale, and the PALM-4U class change, 2030/2040/2050 (`scripts/microclimate_checks_tallinn.py`). |
| `population_by_region.csv` | 4 | Population of the energy balance (MAED-City) and of the mobility zones (internal, OD), 2019-2050, four cities, BAU and pathway (`scripts/paper_per_capita.py`). |
| `table4_per_capita.csv` | 4 | t CO2 per inhabitant (energy-balance population, the D3.3 basis) in 2019, 2030 and 2050, change, cumulative 2019-2050, final energy MWh per inhabitant 2050; total and within the city. |
| `backcast_tallinn_series.csv` | - | CO2 per inhabitant within the city against 2019, pathway and backcast solution closest to it, with the D3.3 targets (needs `--dashboards`). |
| `backcast_tallinn_multiples.csv` | - | Lever multiples of that backcast solution, natural-unit level and timing flag. |

The "Figure" column gives the numbering of the earlier drafts; the CSV names keep it.

## Figures of draft v5

`scripts/make_paper_figures.py` draws the figures of draft v5 (11 December 2026) from these files into `figures/`
(PNG at 300 dpi and PDF); the PALM-4U and ABM light points come from `scripts/calibration_targets.py`.

| Draft v5 | File in `figures/` | Data |
|---|---|---|
| Fig. 1 | `fig1_framework` | none (diagram) |
| Fig. 2 | `fig2_tallinn_microclimate` | `fig4_tallinn_microclimate.csv`, PALM-4U targets |
| Fig. 3 | `fig3_tallinn_transport` | `fig5_tallinn_interventions.csv`, `fig5_tallinn_car_share.csv`, ABM light pathway shares |
| Fig. 4 | `fig4_tallinn_energy_emissions` | `fig6_tallinn_energy_demand.csv`, `fig6_tallinn_emissions.csv` |
| Fig. 5 | `fig5_granollers_transfer` | `granollers_emissions_band.csv` (a), `fig8b_granollers_car_share.csv` (b; current configuration and the D69 band; the variant with Tallinn's parameters is kept in the CSV but not drawn) |
| Fig. 5, alternatives | `fig5_granollers_transfer_alt_a`, `_alt_b`, `_alt_c` | as Fig. 5, with the 10-90 % band of variant (a), (b) or (c) of `docs/transfer_band.md` shaded and its median dashed (D69 ends named in the caption) |

## Fig. 8b (Fig. 5 of draft v5): variants

`fig8b_granollers_car_share.csv` holds four variants of the Granollers car pkm share and the quantiles of the
transfer-band variants. Granollers has no ABM light run; every variant is a transfer from the donor cities.
Car-driver pkm share (%):

{variants_table(fig8b)}

- **transferred, similarity-weighted (current configuration):** logit scale and adjustment as the weighted means of
  the donors (Tallinn 0.73, Naples 0.27, South Westphalia 0; D56); lever factors fitted to the central transferred
  single-measure effects in 2040 at the intensities of the KNOWING pathway figure (D55).
- **Tallinn mode-choice parameters:** Tallinn's calibrated logit scale, adjustment and lever factors with the
  Granollers inputs (Tallinn's factors are fitted to Tallinn's ABM light effects, not to the transferred ones). It
  ends at almost the same 2050 share as the configuration; the paths differ in between.
- **transfer band (D69), weak and strong end:** lever factors fitted to the two ends of the measure-specific transfer
  band (`data/transfer_band_granollers/response_band.json`, knowing-city-dashboards), logit scale and adjustment as
  configured. The band shows the uncertainty of the transfer: the weak end keeps the car-driver share near the BAU
  (the EV lever, which lowers the cost of driving, offsets the weak measures), the strong end lowers it by more than
  20 pp.
- **transfer band (a)-(d):** pointwise quantiles over 1,000 draws of the cross-test ratios (`docs/transfer_band.md`,
  `scripts/transfer_band_analysis.py`, which writes `data/transfer_band_granollers/band_paths.csv`; this script reads
  that file): (a) one ratio per measure, drawn independently; (b) one common ratio for all measures; (c) as (a),
  ratios of the Tallinn-Naples pairs only; (d) the central effects times the median ratio.

`scripts/fit_granollers.py` fits the Granollers logit instead to the v8 checkpoints of
`granollers_integrated_model.py` (car fossil, PT and active km per resident, PI = 1), with free lever factors (0.01
to 100) and within the transfer band of D56 (0.27 to 3.5 times the transferred factors); the results are in
`granollers_recalibration.csv` (not generated by this script; the fit takes about 15 minutes). Neither fit
reproduces the v8 trajectories after 2019, and both lower the car-driver share at PI = 1 to about 11 % in 2050. No
v8 fit is in the CSV. Which variants Fig. 5 shows is the authors' decision (issue #13); `scripts/make_paper_figures.py`
draws the first two.
"""


def main() -> int:
    OUT.mkdir(exist_ok=True)
    t = frames("tallinn")
    data = {
        "fig4_tallinn_microclimate": tallinn_microclimate(),
        "fig5_tallinn_interventions": tallinn_interventions(t),
        "fig5_tallinn_car_share": car_share(t),
        "fig6_tallinn_energy_demand": energy_demand(t),
        "fig6_tallinn_supply": supply(t),
        "fig6_tallinn_emissions": emissions(t),
        "fig8b_granollers_car_share": granollers_car_share(),
        "granollers_emissions_band": granollers_emissions_band(),
        "emissions_naples": emissions(frames("naples")),
        "emissions_south_westphalia": emissions(frames("south_westphalia")),
        "targets_naples": targets("naples"),
        "targets_south_westphalia": targets("south_westphalia"),
    }
    for name, d in data.items():
        d.to_csv(OUT / f"{name}.csv", index=False, float_format="%.6g")
    quicklook(data)
    commit, tag, clean = git_state()
    (OUT / "README.md").write_text(readme(commit, tag, clean, data["fig8b_granollers_car_share"]), encoding="utf-8")
    print(f"{len(data)} CSV files and quick-look plots -> {OUT.relative_to(ROOT)} (commit {commit}, tag {tag})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
