"""Land use sub-model (South Westphalia): the sink reproduces the CLUMondo series of the published Vensim model
(Zenodo 10.5281/zenodo.18412629) and its measures act only with the policy.
Run: python -m pytest tests/test_landuse.py"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc
import energy_demand as edm
import energy_supply as esm
import landuse
import mobility

SWF = cc.SOUTH_WESTPHALIA


def _run(pi):
    ed = edm.run_energy_demand(SWF, mobility.run_mobility(SWF, pi))
    es = esm.run_energy_supply(SWF, ed)
    return landuse.run_landuse(SWF, pi, es), es


def test_baseline_reproduces_clumondo():
    d = landuse.read_clumondo(SWF.land_use.xlsx_path)
    lu, _ = _run(0.0)
    yrs = list(lu["years"])
    for y in range(2024, 2051):
        assert lu["sink_baseline"][yrs.index(y)] == pytest.approx(d.loc[y, "baseline"] * 44 / 12 * 1000, rel=1e-12)
    assert lu["sink_baseline"][0] == lu["sink_baseline"][yrs.index(2024)]  # 2024 held for 2019-2023


def test_measures_act_with_the_policy_only():
    bau, _ = _run(0.0)
    path, _ = _run(1.0)
    d = landuse.read_clumondo(SWF.land_use.xlsx_path)
    yrs = list(path["years"])
    for k in ("sink_afforestation", "sink_backlanes", "sink_mixed_forest", "sink_wind_land"):
        assert np.all(bau[k] == 0), k
    assert path["sink_afforestation"][yrs.index(2050)] == pytest.approx(d.loc[2050, "afforestation_gradual"] * 44 / 12 * 1000)
    assert path["sink_wind_land"][yrs.index(2030)] < 0 and path["wind_turbines_new"][-1] > 0
    assert np.allclose(path["sink_total"], sum(path[k] for k in ("sink_baseline", "sink_afforestation",
                                                                  "sink_backlanes", "sink_mixed_forest",
                                                                  "sink_wind_land")))


def test_wind_loss_fit_and_other_cities():
    assert landuse.fit_wind_loss(SWF.land_use.xlsx_path) == pytest.approx(SWF.land_use.wind_loss_tc_per_turbine, abs=1)
    for name in ("TALLINN", "NAPLES", "GRANOLLERS"):
        assert getattr(cc, name).land_use is None


def test_wind_loss_profile_keeps_the_total():
    import copy
    import dataclasses

    _, es = _run(1.0)
    one = copy.deepcopy(SWF.land_use)
    one.wind_loss_profile = "one_off"
    a = landuse.run_landuse(dataclasses.replace(SWF, land_use=one), 1.0, es)
    b = landuse.run_landuse(SWF, 1.0, es)
    yrs = list(a["years"])
    k = yrs.index(2030)
    new = np.diff(a["wind_turbines_new"], prepend=0.0)
    # construction year: the direct loss plus the first edge year
    edge = (SWF.land_use.wind_loss_tc_per_turbine - SWF.land_use.wind_direct_tc_per_turbine) / SWF.land_use.wind_edge_years
    assert b["sink_wind_land"][k] < 0 and b["sink_wind_land"][k] > a["sink_wind_land"][k]
    # over an infinite horizon the totals agree: the one-off total equals direct + all edge years
    total_one = a["sink_wind_land"].sum()
    tail = sum(new[i] * edge * max(0, SWF.land_use.wind_edge_years - (len(yrs) - i)) for i in range(len(yrs)))
    assert b["sink_wind_land"].sum() - tail * 44 / 12 / 1000 == pytest.approx(total_one, rel=1e-9)
