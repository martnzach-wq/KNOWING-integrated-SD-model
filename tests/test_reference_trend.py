"""Reference utility trend of the logit mode choice restricted to a traffic type."""

import copy
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc
import mobility


def _shares(city, zone):
    mm = mobility.MobilityModel(city, pi_scenario=0.0)
    mm.run()
    t = mm.trips[:, :, :, mobility.TT_IDX[zone], :].sum(axis=(2, 3))
    return t / t.sum(axis=1, keepdims=True)


def test_trend_of_internal_trips_leaves_origin_destination_trips_unchanged():
    base, both, internal = (copy.deepcopy(cc.SOUTH_WESTPHALIA) for _ in range(3))
    base.mobility.reference_utility_trend = {}
    internal.mobility.reference_utility_trend_traffic_types = ("internal",)
    od, inner = "origin destination", "internal"
    np.testing.assert_allclose(_shares(internal, inner), _shares(both, inner), atol=1e-12)
    np.testing.assert_allclose(_shares(internal, od), _shares(base, od), atol=1e-12)
    assert np.abs(_shares(both, od) - _shares(base, od)).max() > 1e-3
