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


def test_naples_volume_curve_reproduces_sfincs():
    """Volume-curve mode of Naples: the reference state gives the SFINCS baseline; full sponge-city uptake comes within
    3 % of the SFINCS sponge-city area; sea-level rise adds area; more rain raises the volume."""
    f = cc.NAPLES_FLOODING
    city = dataclasses.replace(cc.NAPLES, flooding=dataclasses.replace(f, sea_level_rise_m={}, measure_uptake={}))
    r = fl.run_flooding(city, years=[2019])
    assert abs(r.flood_volume_million_m3.iloc[0] - 5.7963) < 1e-9 and abs(r.flood_area_km2.iloc[0] - 8.0037) < 1e-9
    sponge = dataclasses.replace(city.flooding, measure_uptake={"sponge_city": {2019: 1.0}})
    a = fl.run_flooding(dataclasses.replace(city, flooding=sponge), years=[2019]).flood_area_km2.iloc[0]
    assert abs(a / 6.5241 - 1) < 0.03
    slr = fl.run_flooding(dataclasses.replace(cc.NAPLES, flooding=f), years=[2050], pi=0.0).flood_area_km2.iloc[0]
    assert abs(slr - 8.0037 - 0.2 * 0.334) < 1e-9
    wet = dataclasses.replace(city.flooding, rain_scale={2019: 1.2})
    assert fl.run_flooding(dataclasses.replace(city, flooding=wet), years=[2019]).flood_volume_million_m3.iloc[0] > 6.5
    assert fl._curve({1.0: 2.0, 2.0: 3.0}, 3.0) == 4.0 and fl._curve({1.0: 2.0}, 0.5) == 1.0


def test_measure_paths_scale_with_pi():
    city = dataclasses.replace(cc.NAPLES, flooding=cc.NAPLES_FLOODING)
    v = {pi: fl.run_flooding(city, years=[2050], pi=pi).flood_volume_million_m3.iloc[0] for pi in (0.0, 0.5, 1.0)}
    assert abs(v[0.0] - 5.7963) < 1e-9 and abs(v[1.0] - (5.7963 - 0.950 - 0.073)) < 1e-9
    assert abs(v[0.5] - (v[0.0] + v[1.0]) / 2) < 1e-9
