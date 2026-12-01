"""Climate response of space heating: without a heating-degree-day trajectory the demand is unchanged; with one,
household space heating scales with HDD / hdd_reference and services by their heating share.
Run: python -m pytest tests/test_energy_demand_hdd.py"""

import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc  # noqa: E402
import energy_demand as ed  # noqa: E402
import mobility as mob  # noqa: E402

HEAT = ("hh_heating_biomass", "hh_heating_solar", "hh_heating_dh", "hh_heating_electric", "hh_heating_fossil")


def _run(city):
    return ed.run_energy_demand(city, mob.run_mobility(city, 1.0))


def test_heating_follows_hdd_and_demonstrators_unchanged():
    city = cc.TALLINN
    assert not city.energy_demand.heating_degree_days_trajectory
    base = _run(city)
    path = {2019: 4000.0, 2050: 3000.0}
    warm = dataclasses.replace(city, energy_demand=dataclasses.replace(
        city.energy_demand, heating_degree_days_trajectory=path, hdd_reference=4000.0, hdd_services_heating_share=0.5))
    out = _run(warm)
    f = np.interp(base["years"], [2019, 2050], [1.0, 0.75])
    for k in HEAT:
        assert np.allclose(out[k], base[k] * f)
    assert np.allclose(out["service_fossil"], base["service_fossil"] * (1 + 0.5 * (f - 1)))
    assert np.allclose(out["hh_other_fossil"], base["hh_other_fossil"])
    assert out["total_households"][-1] < base["total_households"][-1]
