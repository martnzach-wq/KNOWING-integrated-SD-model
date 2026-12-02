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
