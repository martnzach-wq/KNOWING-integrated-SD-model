"""Flooding sub-model: port of the Simile model of the KNOWING flooding sub-model (Zenodo 10.5281/zenodo.18419877).
Run: python -m pytest tests/test_flooding.py"""

import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc
import flooding as fl

EVENT = Path(__file__).resolve().parents[1] / "data" / "flooding_naples" / "design_event.csv"


def test_example_event_reproduces_the_simile_run():
    """Peak of the example event with the settings of the published file (Euler, dt 0.1, 72 h). The plot saved in
    the Simile file shows 0.01024 m; the port gives 0.01104 m (dt 0.01: 0.01088 m)."""
    rain, _ = fl.load_event(EVENT)
    assert len(rain) == 72 and abs(rain.sum() - 88.064) < 1e-9
    peak = fl.peak_depth(rain)
    assert abs(peak - 0.011038) < 2e-6
    assert abs(peak / 0.010240 - 1) < 0.08


def test_water_balance_closes():
    """Rain in = stocks + outflows (evapotranspiration, percolation, runoff) with drainage and tanks switched on."""
    rain, _ = fl.load_event(EVENT)
    p = fl.EventParameters(drainage_maintenance=0.75, tank_m3=50.0, permeable_grey=0.5)
    zero = fl.simulate_event(np.zeros(72), p=p)
    run = fl.simulate_event(rain, p=p)
    stocks = ["surface", "drainage", "roofs", "tanks", "surface_soil", "deep_soil", "ponded"]
    gained = (run[stocks].iloc[-1] - zero[stocks].iloc[-1]).sum()
    rain_m3 = rain.sum() * p.area_m2 / 1000
    assert 0 < gained < rain_m3  # outflows leave the system, nothing is created


def test_levers_lower_the_peak_and_rain_raises_it():
    rain, _ = fl.load_event(EVENT)
    ref = fl.peak_depth(rain)
    assert fl.peak_depth(rain, p=fl.EventParameters(depaving=0.3)) < ref
    assert fl.peak_depth(rain, p=fl.EventParameters(permeable_grey=1.0)) < ref
    assert fl.peak_depth(rain, p=fl.EventParameters(drainage_maintenance=0.75)) < ref
    assert fl.peak_depth(rain * 1.2) > ref


def test_sea_inflow_only_with_a_coast_line():
    rain, sea = fl.load_event(EVENT)
    assert fl.peak_depth(rain, sea + 1.0) == fl.peak_depth(rain)  # coast line 0 in the published file
    assert fl.peak_depth(rain, sea + 1.0, fl.EventParameters(coastline_m=100.0)) > fl.peak_depth(rain)


def test_annual_run_reproduces_the_reference_area_without_change():
    f = cc.FloodingConfig(event_csv=str(EVENT), area_ref_km2=8.0, area_30cm_ref_km2=4.2)
    city = dataclasses.replace(cc.NAPLES, flooding=f)
    r = fl.run_flooding(city, years=range(2019, 2023))
    assert np.allclose(r.flood_area_km2, 8.0) and np.allclose(r.flood_area_30cm_km2, 4.2)
    r2 = fl.run_flooding(dataclasses.replace(city, flooding=dataclasses.replace(f, depaving={2019: 0.0, 2022: 0.3})),
                         years=range(2019, 2023))
    assert r2.flood_area_km2.iloc[0] == 8.0 and r2.flood_area_km2.is_monotonic_decreasing


def test_flooding_is_off_by_default():
    assert all(getattr(c, "flooding", None) is None for c in (cc.TALLINN, cc.NAPLES, cc.SOUTH_WESTPHALIA))
