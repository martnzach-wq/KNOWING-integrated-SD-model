"""scripts/lever_identifiability.py: the profiled objective is the joint-fit objective of docs/calibration.md, and
every lever factor on a bound of the fit is profiled."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import calibration_targets as ct  # noqa: E402
import lever_identifiability as li  # noqa: E402


def test_every_factor_on_a_bound_is_profiled():
    on_bound = {(city, k) for city in ("tallinn", "naples", "south_westphalia")
                for k, v in ct.get_city(city).mobility.lever_calibration.items() if v in li.FIT_BOUNDS}
    assert on_bound == set(li.AFFECTED) - li.REFITTED


@pytest.mark.parametrize("city", ["naples", "south_westphalia"])
def test_objective_at_the_configured_factor_matches_the_report(city):
    lever = next(lv for c, lv in li.AFFECTED if c == city)
    o = li.objective(city, lever, ct.get_city(city).mobility.lever_calibration[lever])
    path = ct.pathway_table(city)
    path = path[path["scenario"] != "base year"]
    assert o["pathway_rmse_pp"] == pytest.approx(ct.metrics(path["error_pp"])["RMSE (pp)"], abs=1e-6)
    assert o["effect_rmse_pp"] == pytest.approx(ct.metrics(ct.effect_table(city)["error_pp"])["RMSE (pp)"], abs=1e-6)
