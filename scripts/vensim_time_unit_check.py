"""Time unit of the population change in the published mobility model (v10), Tallinn.

The published model runs in years (``TIME STEP = 1 Year``, ``SimYear = Time``, comment "was: 2009 + Time / 12").
Its data ``HB PopNetIncrease`` (``mob_inp10.xlsx``, source of ``mob_inp.vdfx``) are compared with the annual
population change of ABM light, scaled to the Vensim base population (``mob_inputs.csv``). The script then integrates
``HB Population = INTEG(HB PopNetIncrease)`` with and without the factor 12 of ``TR DemandIncreasePop``.

    python scripts/vensim_time_unit_check.py
"""

from __future__ import annotations

import csv
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent


def vensim_increase() -> dict[int, float]:
    """HB PopNetIncrease[internal] of mob_inp10.xlsx by year."""
    ws = openpyxl.load_workbook(ROOT / "mob_inp10.xlsx", data_only=True)["mob_inp"]
    rows = [[c.value for c in r if c.value not in (None, "")] for r in ws.iter_rows()]
    rows = [r for r in rows if r]
    years = next(r for r in rows if r[0] == "SimYear")[1:]
    vals = next(r for r in rows if r[0] == "HB PopNetIncrease" and r[1] == "internal")[2:]
    return dict(zip(years, vals, strict=False))


def vensim_base_population() -> float:
    with open(ROOT / "mob_inputs.csv", encoding="utf-8-sig") as f:
        row = next(r for r in csv.reader(f, delimiter=";") if r[0] == "HB Population")
    return float(row[1])


def abm_population() -> dict[int, float]:
    key = {"base": 2019, "2030": 2030, "2040": 2040, "2050": 2050}
    with open(ROOT / "abm_base_year" / "abm_light_population.csv") as f:
        return {key[r["year"]]: float(r["population"]) for r in csv.DictReader(f)
                if r["region"] == "tallinn" and r["area"] == "core"}


def main() -> None:
    inc, base, abm = vensim_increase(), vensim_base_population(), abm_population()
    scale = base / abm[2019]
    print(f"Vensim base population {base:,.0f}; ABM light 2019 {abm[2019]:,.0f}; ratio {scale:.4f}")
    print("| period | ABM light (persons/year) | / 12 x ratio | HB PopNetIncrease |")
    print("|---|---:|---:|---:|")
    for a, b in [(2019, 2030), (2030, 2040), (2040, 2050)]:
        rate = (abm[b] - abm[a]) / (b - a)
        print(f"| {a}-{b} | {rate:,.1f} | {rate / 12 * scale:,.1f} | {inc[a]} |")
    # HOLD BACKWARD: the value of the latest data year at or before t; Euler step of one year
    years = sorted(inc)
    step = {t: inc[max(y for y in years if y <= t)] for t in range(2019, 2050)}
    growth = sum(step.values())
    pop_v10, pop_x12 = base + growth, base + 12 * growth
    print(f"HB Population 2050 as published: {pop_v10:,.0f} (+{growth:,.0f}, +{growth / base:.1%})")
    print(f"HB Population 2050 with the factor 12: {pop_x12:,.0f} (+{12 * growth:,.0f}, +{12 * growth / base:.1%})")
    print(f"ABM light 2019-2050: +{abm[2050] - abm[2019]:,.0f} (+{abm[2050] / abm[2019] - 1:.1%})")
    print(f"distance per person 2050 (TR TotalDistancePerModePerYearPerPerson) too high by {pop_x12 / pop_v10 - 1:.1%}")


if __name__ == "__main__":
    main()
