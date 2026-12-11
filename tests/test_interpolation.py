"""interpolation.py: linear mode is np.interp; PCHIP passes through the keyframes, keeps monotone segments monotone
and is flat outside; the mode follows the city and defaults to linear."""

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import city_config  # noqa: E402
import interpolation  # noqa: E402

XP = [2019, 2025, 2030, 2040, 2050]
FP = [0.0, 0.1, 0.5, 0.9, 1.0]
X = np.arange(2015, 2056)


def test_linear_is_np_interp():
    assert interpolation.current() == "linear"
    np.testing.assert_array_equal(interpolation.interp(X, XP, FP), np.interp(X, XP, FP))


def test_pchip_keyframes_monotone_flat_outside():
    with interpolation.mode("pchip"):
        y = interpolation.interp(X, XP, FP)
        assert interpolation.interp(2030, XP, FP) == pytest.approx(0.5)
    np.testing.assert_allclose(y[np.isin(X, XP)], FP, atol=1e-12)
    assert np.all(np.diff(y) >= -1e-12)
    assert np.all(y[X < 2019] == 0.0) and np.all(y[X > 2050] == 1.0)
    assert not np.allclose(y, np.interp(X, XP, FP))


def test_two_keyframes_stay_linear():
    with interpolation.mode("pchip"):
        np.testing.assert_array_equal(interpolation.interp(X, [2019, 2050], [1, 2]), np.interp(X, [2019, 2050], [1, 2]))


def test_mode_restored_and_validated():
    with pytest.raises(RuntimeError), interpolation.mode("pchip"):
        raise RuntimeError
    assert interpolation.current() == "linear"
    with pytest.raises(ValueError), interpolation.mode("cubic"):
        pass


def test_city_default_and_follows_city():
    assert all(
        getattr(city_config, n).interpolation == "linear"
        for n in ("TALLINN", "NAPLES", "SOUTH_WESTPHALIA", "GRANOLLERS")
    )
    seen = interpolation.follows_city(lambda city: interpolation.current())
    assert seen(dataclasses.replace(city_config.NAPLES, interpolation="pchip")) == "pchip"
    assert seen(city_config.NAPLES) == "linear" and interpolation.current() == "linear"
