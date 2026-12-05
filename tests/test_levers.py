"""
Lever tests: every lever is neutral in BAU (PI = 0), and removing it at PI = 1 moves its indicator in the expected
direction (or, for the levers listed as inactive in a city, changes nothing). Definitions and the reasons for
inactive levers: scripts/lever_effects.py; table: docs/levers.md.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import lever_effects as le  # noqa: E402

CASES = [(city, kind, lever) for city in le.CITIES for kind, lever in le.LEVERS]
IDS = [f"{c}-{lv}" for c, _, lv in CASES]


@pytest.mark.parametrize(("city", "kind", "lever"), CASES, ids=IDS)
def test_neutral_at_pi0(city, kind, lever):
    assert le.max_abs_diff(le.removed(city, kind, lever, 0.0), le.base(city, 0.0)) == 0.0


@pytest.mark.parametrize(("city", "kind", "lever"), CASES, ids=IDS)
def test_direction_at_pi1(city, kind, lever):
    full = le.base(city, 1.0)
    without = le.removed(city, kind, lever, 1.0)
    indicator, sign = le.expectation(city, kind, lever)
    if sign == 0:
        assert le.max_abs_diff(without, full) == 0.0, le.INACTIVE[(city, lever)]
        return
    assert le.max_abs_diff(without, full) > 0.0
    if sign is None:
        return
    d = le.indicators(without)[indicator] - le.indicators(full)[indicator]
    assert sign * d > 0, f"{indicator}: {d:+.4g}"


def test_granollers_gap():
    """BAU and PI = 1 share the EV curve and the building pathway; the gap is local power and mode shift."""
    g = le.granollers_gap().set_index("part")["difference (kt)"]
    assert g["em_other"] == pytest.approx(0.0, abs=1e-9)
    assert -g["em_elec_prod"] > -g["em_transport"] > 0
    ev = [le.base("granollers", pi)["mobility"].loc[2050, "ev_share_pct"] for pi in (0.0, 1.0)]
    assert ev[0] == pytest.approx(ev[1])
