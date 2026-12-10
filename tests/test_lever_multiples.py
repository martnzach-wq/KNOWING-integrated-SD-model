"""Single-lever multiples (strategy dashboards, backcasting): mobility lever_pi and the volume / carrier-mix split of
the energy levers. With every multiple at 1 the pathway is reproduced; a multiple of 0 removes the lever's part.
Run: python -m pytest tests/test_lever_multiples.py"""

import copy
import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc  # noqa: E402
import energy_demand as edm  # noqa: E402
import mobility  # noqa: E402

GROUP_ROWS = {"households": [k for k in edm.CETS_ROWS if k.startswith("hh_")]}


def _with(city, **mob):
    m = copy.copy(city.mobility)
    for k, v in mob.items():
        setattr(m, k, v)
    return dataclasses.replace(city, mobility=m)


def _ed(city, pi=1.0):
    return edm.run_energy_demand(city, mobility.run_mobility(city, pi))


def test_lever_pi_neutral_and_effective():
    c = cc.TALLINN
    base = mobility.run_mobility(c, 1.0)
    same = mobility.run_mobility(_with(c, lever_pi={"parking": 1.0, "ev": 1.0}), 1.0)
    assert np.array_equal(base["ev_share"], same["ev_share"])
    no_ev = mobility.run_mobility(_with(c, lever_pi={"ev": 0.0}), 1.0)
    bau = mobility.run_mobility(c, 0.0)
    assert np.allclose(no_ev["ev_share"], bau["ev_share"])
    more_parking = mobility.MobilityModel(_with(c, lever_pi={"parking": 2.0}), 1.0)
    assert more_parking.PI_Parking == 2.0 and more_parking.PI_Capacity == 1.0


def test_lever_split_reproduces_path_and_separates_volume():
    c = cc.TALLINN
    ed = c.energy_demand
    full = _ed(c)

    def split(volume, mix):
        return dataclasses.replace(c, energy_demand=dataclasses.replace(
            ed, lever_split={"households": {"volume": volume, "mix": mix}}))

    one = _ed(split(1.0, 1.0))
    for k in GROUP_ROWS["households"]:
        if k in full:
            assert np.allclose(one[k], full[k], rtol=1e-12, atol=1e-9), k
    bau = _ed(c, 0.0)
    no_volume = _ed(split(0.0, 1.0))
    tot = sum(no_volume[k] for k in GROUP_ROWS["households"] if k in no_volume and k != "hh_cooling_electric")
    ref = sum(bau[k] for k in GROUP_ROWS["households"] if k in bau and k != "hh_cooling_electric")
    # volume at the reference, carrier mix of the pathway; the cooling row belongs to the group but is rescaled by
    # the cooling degree days afterwards, hence the small tolerance
    assert np.allclose(tot, ref, rtol=2e-4)


def test_lever_split_mix_tempo_brings_the_carrier_mix_forward():
    c = cc.SOUTH_WESTPHALIA
    ed = c.energy_demand

    def split(tempo):
        return dataclasses.replace(c, energy_demand=dataclasses.replace(
            ed, lever_split={g: {"mix_tempo": tempo} for g in ("households", "services", "industry")}))

    full, one, fast = _ed(c), _ed(split(1.0)), _ed(split(2.0))
    industry = ("manufacturing", "agriculture", "construction")
    rows = [k for k in edm.CETS_ROWS if k in full and k != "hh_cooling_electric"
            and (k.startswith(("hh_", "service", "industry")) or k in industry)]
    for k in rows:
        assert np.allclose(one[k], full[k], rtol=1e-12, atol=1e-9), k
        assert fast[k].min() >= -1e-9, k  # shares of the CETS path only: no row turns negative
    years = list(full["years"])
    i2030, i2050 = years.index(2030), years.index(2050)
    fossil = [k for k in rows if k.endswith("fossil")]
    # at tempo 2 the fossil rows of 2030 are lower than on the pathway; group totals stay (up to the heating degree
    # day scaling of the space-heating rows, which moves with the mix between heating and other uses)
    assert sum(fast[k][i2030] for k in fossil) < sum(full[k][i2030] for k in fossil)
    assert np.isclose(sum(fast[k][i2030] for k in rows), sum(full[k][i2030] for k in rows), rtol=1e-3)
    assert np.isclose(sum(fast[k][i2050] for k in fossil), sum(full[k][i2050] for k in fossil), rtol=1e-9)


def test_ev_tempo_brings_the_ev_path_forward():
    c = cc.SOUTH_WESTPHALIA

    def ev(tempo):
        return mobility.run_mobility(_with(c, lever_pi={"ev_tempo": tempo}), 1.0)["ev_share"]

    one, fast, base = ev(1.0), ev(1.5), mobility.run_mobility(c, 1.0)["ev_share"]
    years = list(range(2019, 2051))
    assert np.array_equal(one, base)  # tempo 1: unchanged
    i2030, i2050 = years.index(2030), years.index(2050)
    assert fast[i2030] > one[i2030]
    assert np.isclose(fast[i2050], one[i2050])  # held at the 2050 share: never beyond the pathway
    assert fast.max() <= one.max() + 1e-9
