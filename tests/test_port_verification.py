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
