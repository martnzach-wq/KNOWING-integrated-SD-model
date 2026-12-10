"""Naples microclimate (NAPLES_MICROCLIMATE): coefficients from the PALM-4U greening run, unsealing that follows
the uptake of the flooding measure secap_infiltration, CDD of MAED-City without measure effect.
Run: python -m pytest tests/test_microclimate_naples.py"""

import copy
import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc
import microclimate as mcm

YEARS = list(cc.YEARS)


def _city(uptake=None):
    fl = copy.copy(cc.NAPLES_FLOODING)
    if uptake is not None:
        fl.measure_uptake = {**fl.measure_uptake, "secap_infiltration": uptake}
    return dataclasses.replace(cc.NAPLES, flooding=fl, microclimate=cc.NAPLES_MICROCLIMATE)


def test_coefficients_from_palm():
    fit = mcm.calibrate(mcm.load_calibration(cc.NAPLES_MICROCLIMATE.calibration_csv))
    assert np.isclose(fit.lam["tmax"][0], 0.0110, atol=5e-4)
    assert np.isclose(fit.lam["tmin"][0], 0.0780, atol=5e-4)
    assert np.allclose(fit.lam["tmax"][1:], 0.0) and np.allclose(fit.lam["tmin"][1:], 0.0)


def test_unsealing_follows_flood_uptake_and_pi():
    full = mcm.run_microclimate(_city(), 1.0)
    i30, i50 = YEARS.index(2030), YEARS.index(2050)
    # 268.6 ha on 11,917 ha: -2.25 pp sealed
    assert np.isclose(full["tmin_features"][i50] - full["tmin_features"][0], -0.078 * 2.254, atol=2e-3)
    assert np.isclose(full["cdd"][i50] / full["cdd_cets"][i50], 1 + 0.335 * full["dT_mean"][i50])
    half = mcm.run_microclimate(_city(), 0.5)
    assert np.isclose(half["dT_mean"][i30], 0.5 * full["dT_mean"][i30])
    later = mcm.run_microclimate(_city({2019: 0.0, 2050: 1.0}), 1.0)
    assert later["dT_mean"][i30] > full["dT_mean"][i30]  # less greening by 2030
    assert np.isclose(later["dT_mean"][i50], full["dT_mean"][i50])


def test_no_effect_without_measure():
    for out in (mcm.run_microclimate(_city(), 0.0), mcm.run_microclimate(_city({2019: 0.0}), 1.0)):
        assert np.allclose(out["dT_mean"], 0.0)
        assert np.allclose(out["cdd"], out["cdd_cets"])
    without_flooding = dataclasses.replace(cc.NAPLES, microclimate=cc.NAPLES_MICROCLIMATE)
    assert np.allclose(mcm.run_microclimate(without_flooding, 1.0)["dT_mean"], 0.0)


def test_default_naples_unchanged():
    assert cc.NAPLES.microclimate is None
    mc = cc.TALLINN.microclimate
    assert mc.unseal_uptake_measure is None and mc.cdd_includes_pathway
