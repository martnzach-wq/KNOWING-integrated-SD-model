"""
Port verification (docs/port_verification.md): the published Vensim models run with PySD against the Python port.
Skipped without PySD (pip install pysd). The parts the port reproduces must agree; the documented deviations must
still be there (a change in either is a change of the port and is reported in the document).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import port_verification as pv

pytest.importorskip("pysd")


@pytest.mark.parametrize("model", pv.MODELS)
@pytest.mark.parametrize("copy", [False, True], ids=["published", "pysd_copy"])
def test_pysd_status(model, copy):
    assert pv.check(model, copy)["failed_at"] == pv.EXPECTED[model][copy]


@pytest.fixture(scope="module")
def micro():
    return pv.microclimate_comparison().set_index("variable")


@pytest.fixture(scope="module")
def supply():
    return pv.energy_supply_comparison().set_index("python")


def test_microclimate_reproduced(micro):
    for feat in ("Sealed area percentage", "Buildings height"):
        for o in ("tmax", "tmin"):
            row = micro.loc[f"{o} contribution: {feat}"]
            assert row.max_diff_calibration_years < 1e-12
            assert row.max_diff_all_years < 1e-3  # building volume interpolated as a product (Python) or per factor
    assert micro.loc["urban feature: Sealed area percentage", "max_diff_all_years"] < 1e-12


def test_microclimate_tree_deviation(micro):
    """Trees: Vensim keeps the 2019 stocks, the port follows the PALM-4U tree pathway (D60)."""
    for o in ("tmax", "tmin"):
        assert micro.loc[f"{o} contribution: Young Trees", "vensim_2050"] == pytest.approx(0, abs=1e-12)
        assert micro.loc[f"{o} contribution: Young Trees", "python_2050"] < 0


@pytest.mark.parametrize("var", ["pv_capacity_mwp", "heat_biomass_chp", "heat_waste_chp", "heat_gas", "heat_oil",
                                 "heat_pump"])
def test_energy_supply_reproduced(supply, var):
    assert supply.loc[var, "max_rel_diff"] < 1e-9


def test_energy_supply_deviations(supply):
    """Documented: electric boilers (gap without the scheduled output, 556e322), PV yield, fossil phase-out."""
    eb = supply.loc["heat_electric_boiler"]
    assert eb.vensim_2050 > eb.python_2050
    assert supply.loc["power_pv", "max_rel_diff"] > 1e-3
    assert supply.loc["power_fossil", "python_2050"] == 0


@pytest.fixture(scope="module")
def land():
    return pv.landuse_comparison().set_index(["component", "python_profile"])


@pytest.mark.parametrize("comp", ["baseline", "afforestation", "backlanes", "mixed_forest"])
def test_landuse_reproduced(land, comp):
    assert land.loc[(comp, "-"), "max_abs_diff_from_2025"] < 1e-9


def test_landuse_deviations(land):
    """Documented: measures start in 2025 (Vensim counts the 2024 CLUMondo step); wind turbines above 2024; the
    one-off wind loss reproduces the CLUMondo land part, direct-and-edge spreads it over the turbine life."""
    assert land.loc[("afforestation", "-"), "diff_2024"] == pytest.approx(1135.0, abs=1)
    one, de = land.loc[("wind_land", "one_off")], land.loc[("wind_land", "direct_and_edge")]
    assert one.diff_2024 == pytest.approx(521.3, abs=1)
    assert one.max_abs_diff_from_2025 < 50
    assert abs(one.python_sum_from_2025 / one.vensim_sum_from_2025 - 1) < 0.01
    assert de.python_sum_from_2025 > one.python_sum_from_2025  # less loss before 2050


@pytest.fixture(scope="module")
def demand():
    return pv.energy_demand_comparison().set_index(["city", "python"])


def test_energy_demand_reproduced(demand):
    d = demand.drop(index="total_services", level="python")
    assert d.max_abs_diff.max() < 1e-9


def test_energy_demand_services(demand):
    """Documented: Vensim reads the services total, the port sums the carrier rows (Tallinn: below the total)."""
    assert demand.loc[("tallinn", "total_services"), "max_abs_diff"] == pytest.approx(26.2, abs=0.1)
    assert demand.loc[("south_westphalia", "total_services"), "max_abs_diff"] < 0.01
