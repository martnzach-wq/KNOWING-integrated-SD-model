"""Granollers microclimate (GRANOLLERS_MICROCLIMATE): tmin coefficient from the PALM-4U run of the Connecta Natura
measures, tmax set to zero, unsealing of the pathway figure (26,880 m2 by 2030), constant CDD without measure effect.
Run: python -m pytest tests/test_microclimate_granollers.py"""

import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc
import microclimate as mcm

YEARS = list(cc.YEARS)


def _city(policy=None):
    mc = cc.GRANOLLERS_MICROCLIMATE
    if policy is not None:
        mc = dataclasses.replace(mc, policy_unseal=policy)
    return dataclasses.replace(cc.GRANOLLERS, microclimate=mc)


def test_coefficients_from_palm():
    fit = mcm.calibrate(mcm.load_calibration(cc.GRANOLLERS_MICROCLIMATE.calibration_csv))
    assert np.allclose(fit.lam["tmax"], 0.0)
    assert np.isclose(fit.lam["tmin"][0], 0.0167, atol=5e-4)
    assert np.allclose(fit.lam["tmin"][1:], 0.0)


def test_unsealing_of_the_pathway_figure():
    full = mcm.run_microclimate(_city(), 1.0)
    i30, i50 = YEARS.index(2030), YEARS.index(2050)
    # 2.688 ha on 1,495 ha: -0.18 pp sealed
    pp = 100 * 2.688 / 1495
    assert np.isclose(full["tmin_features"][i30] - full["tmin_features"][0], -0.0167 * pp, atol=2e-4)
    assert np.isclose(full["tmin_features"][i50], full["tmin_features"][i30])
    assert np.allclose(full["tmax_features"], full["tmax_features"][0])
    assert np.isclose(full["cdd"][i50] / full["cdd_cets"][i50], 1 + 0.335 * full["dT_mean"][i50])
    half = mcm.run_microclimate(_city({2019: 0.634, 2050: 0.634}), 1.0)
    assert np.isclose(half["dT_mean"][i30], 0.5 * full["dT_mean"][i30])


def test_no_effect_without_measure():
    for out in (mcm.run_microclimate(_city(), 0.0), mcm.run_microclimate(_city({2019: 0.0}), 1.0)):
        assert np.allclose(out["dT_mean"], 0.0)
        assert np.allclose(out["cdd"], out["cdd_cets"])


def test_default_granollers_unchanged():
    assert cc.GRANOLLERS.microclimate is None
