"""Interpolation of keyframe trajectories onto the annual grid.

``linear`` reproduces the Vensim lookups (``GET XLS LOOKUPS``, ``WITH LOOKUP``): straight segments between the
keyframes, flat outside them. ``pchip`` uses the shape-preserving piecewise cubic Hermite interpolant
(``scipy.interpolate.PchipInterpolator``): it passes through the same keyframes, keeps monotone segments monotone and
has no kinks at the keyframes; outside the keyframes the series stays flat, as with ``linear``. Series with fewer
than three keyframes are linear in both modes.

The mode is set per city (``CityConfig.interpolation``) and applies to the sub-model run functions decorated with
``follows_city``. Response curves (temperature, flood depth) and the tempo remapping of a trajectory stay linear.
"""

from __future__ import annotations

import contextlib
import functools

import numpy as np

MODES = ("linear", "pchip")
_stack = ["linear"]


def current() -> str:
    """The interpolation mode in force."""
    return _stack[-1]


@contextlib.contextmanager
def mode(name: str):
    """Set the interpolation mode within a ``with`` block."""
    if name not in MODES:
        raise ValueError(f"interpolation must be one of {MODES}, not {name!r}")
    _stack.append(name)
    try:
        yield
    finally:
        _stack.pop()


def follows_city(func):
    """Run ``func(city, ...)`` with the interpolation mode of ``city`` (``linear`` where the city sets none)."""

    @functools.wraps(func)
    def wrapper(city, *args, **kwargs):
        with mode(getattr(city, "interpolation", None) or "linear"):
            return func(city, *args, **kwargs)

    return wrapper


def interp(x, xp, fp):
    """Values of the keyframes ``(xp, fp)`` at ``x``, in the mode in force; ``xp`` increasing."""
    if _stack[-1] == "linear" or len(xp) < 3:
        return np.interp(x, xp, fp)
    from scipy.interpolate import PchipInterpolator

    xp = np.asarray(xp, dtype=float)
    out = PchipInterpolator(xp, np.asarray(fp, dtype=float))(np.clip(np.asarray(x, dtype=float), xp[0], xp[-1]))
    return float(out) if np.ndim(x) == 0 else out


def series(points: dict, x):
    """Values of the keyframes ``{year: value}`` at ``x``, in the mode in force."""
    ys = sorted(points)
    return interp(x, ys, [points[y] for y in ys])
