"""Urban development in the reference (MicroclimateConfig.development_in_reference): building heights follow the
PALM-4U pathway at every PI, so BAU (PI = 0) carries the development and the pathway (PI = 1) is unchanged.
Run: python -m pytest tests/test_microclimate_development.py"""

import copy
import dataclasses
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc  # noqa: E402
import microclimate as mcm  # noqa: E402


def _city(flag: bool, coupling):
    mc = copy.copy(cc.TALLINN.microclimate)
    mc.development_in_reference, mc.coupling = flag, coupling
    return dataclasses.replace(cc.TALLINN, microclimate=mc)


def test_development_in_reference():
    for coupling in (None, "traffic_calming"):
        on, off = _city(True, coupling), _city(False, coupling)
        p1_on, p1_off = mcm.run_microclimate(on, 1.0), mcm.run_microclimate(off, 1.0)
        for k in ("tmax_features", "tmin_features", "cdd"):
            assert np.array_equal(p1_on[k], p1_off[k]), k  # pathway unchanged
        p0_on, p0_off = mcm.run_microclimate(on, 0.0), mcm.run_microclimate(off, 0.0)
        assert np.allclose(p0_off["tmax_features"], p0_off["tmax_features"][0])  # no feature change without it
        assert not np.allclose(p0_on["tmax_features"], p0_on["tmax_features"][0])  # development in BAU
