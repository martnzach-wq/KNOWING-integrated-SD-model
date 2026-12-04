"""
Port verification (docs/port_verification.md). PySD status: the stage at which each Vensim model fails must stay
as documented (skipped without PySD). Comparison with Vensim run exports: skipped until the exports are in
tests/fixtures/vensim/.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import port_verification as pv  # noqa: E402

EXPORTS = Path(__file__).resolve().parent / "fixtures" / "vensim"


@pytest.mark.parametrize("model", pv.MODELS)
def test_pysd_status(model):
    pytest.importorskip("pysd")
    assert pv.check(model)["failed_at"] == pv.EXPECTED[model]


@pytest.mark.skipif(not any(EXPORTS.glob("*.csv")), reason="Vensim run exports not yet available "
                    "(docs/port_verification.md, 'Vensim exports needed')")
def test_against_vensim_exports():
    pytest.fail("Vensim exports found: add the variable mapping and the comparison (docs/port_verification.md)")
