"""
Calibration targets per demonstrator (targets, tolerances and model values: scripts/calibration_targets.py;
report: docs/calibration.md). Superseded targets and the Granollers v8 trajectories after 2019 are strict
xfail tests, so that a gap closing unnoticed also fails the suite.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import calibration_targets as ct  # noqa: E402

ABM_CITIES = list(ct.ABM_FILES)


@pytest.mark.parametrize("city", ABM_CITIES)
def test_abm_base_year_split(city):
    p = ct.pathway_table(city)
    err = p.loc[p.scenario == "base year", "error_pp"].abs().max() / 100
    assert err <= ct.TOL_BASE_YEAR_CITY.get(city, ct.TOL_BASE_YEAR)


@pytest.mark.parametrize("city", ABM_CITIES)
def test_abm_pathway_shares(city):
    p = ct.pathway_table(city)
    err = p.loc[p.scenario != "base year", "error_pp"].abs().max()
    assert err <= ct.TOL_PATHWAY_PP[city]


@pytest.mark.parametrize("city", ABM_CITIES)
def test_abm_single_measure_effects(city):
    rmse = ct.metrics(ct.effect_table(city)["error_pp"])["RMSE (pp)"]
    assert rmse <= ct.TOL_EFFECT_RMSE_PP


def test_tallinn_direct_co2_2019():
    v = ct.tallinn_direct_co2_2019()
    assert abs(v / ct.TALLINN_DIRECT_CO2_2019 - 1) <= ct.TOL_DIRECT_CO2


def test_tallinn_district_heat_fossil_free_2040():
    heat = ct.tallinn_dh_fossil_heat(1.0)
    assert (heat.loc[2040:] <= 1e-9).all()


def test_tallinn_bau_drift():
    assert ct.tallinn_bau_drift_pp() <= ct.TOL_BAU_DRIFT_PP


def test_tallinn_palm_temperatures():
    assert ct.tallinn_palm_table()["error_K"].abs().max() <= ct.TOL_PALM_K


def test_tallinn_cdd_reduction():
    assert ct.tallinn_cdd_table()["error_pp"].abs().max() <= ct.TOL_CDD_PP


@pytest.mark.xfail(strict=True, reason="superseded: the Vensim target of 20 % car share in 2050 (D2.4) was replaced "
                   "by the ABM light all-measures pathway (29.9 % car + passenger pkm in 2050)")
def test_tallinn_car_share_2050_vensim_target():
    assert abs(ct.tallinn_car_share_2050() - 0.20) <= 0.02


@pytest.mark.xfail(strict=True, reason="superseded: the 35 % target of calibrate_naples.py predates the ABM light "
                   "pathway calibration")
def test_naples_car_share_2050_old_target():
    assert abs(ct.naples_car_share_2050() - 0.35) <= 0.02


def _granollers(variable, year):
    g = ct.granollers_table()
    return float(g.loc[(g.variable == variable) & (g.year == year), "error_pct"].iloc[0]) / 100


GRANOLLERS_VARS = ["car fossil (km/cap/yr)", "public transport (km/cap/yr)", "active (km/cap/yr)",
                   "electricity emissions (kt)"]


@pytest.mark.parametrize("variable", GRANOLLERS_VARS)
def test_granollers_2019(variable):
    assert abs(_granollers(variable, 2019)) <= ct.TOL_GRANOLLERS_2019


GAP = ("the mode-choice scale and lever factors are transferred from the donors at the intensities of the pathway "
       "figure (D55/D56); the v8 checkpoints include street greening and car-occupancy measures it does not contain")


@pytest.mark.parametrize("variable", GRANOLLERS_VARS[:3])
@pytest.mark.parametrize("year", ct.GRANOLLERS_YEARS[1:])
@pytest.mark.xfail(strict=True, reason=GAP)
def test_granollers_mobility_trajectory(variable, year):
    assert abs(_granollers(variable, year)) <= ct.TOL_GRANOLLERS_TRAJ


EM_FAIL = {2030, 2050}  # outside the tolerance (docs/calibration.md); strict, so a closing gap is noticed


@pytest.mark.parametrize("year", [pytest.param(y, marks=pytest.mark.xfail(strict=True, reason=GAP)) if y in EM_FAIL
                                  else y for y in ct.GRANOLLERS_YEARS[1:]])
def test_granollers_electricity_emissions(year):
    assert abs(_granollers("electricity emissions (kt)", year)) <= ct.TOL_GRANOLLERS_TRAJ
