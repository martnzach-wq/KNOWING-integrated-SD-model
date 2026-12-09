"""Regression baseline: every demonstrator at PI = 0 and PI = 1 reproduces tests/golden/ (rtol 1e-9).

A deliberate change of model behaviour regenerates the golden files with scripts/update_golden.py in the same
commit and explains the change in CHANGELOG.md.
Run: python -m pytest tests/test_regression.py"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_model import CITIES, SUBMODELS, run  # noqa: E402
from update_golden import GOLDEN, PIS, PKM_METHOD  # noqa: E402

CASES = [(city, label) for city in CITIES for label in PIS]


@pytest.mark.parametrize("city,label", CASES)
def test_matches_golden(city, label):
    frames = run(city, PIS[label], PKM_METHOD)
    assert sorted(frames) == sorted(p.stem for p in (GOLDEN / city / label).glob("*.csv")), f"{city} {label}"
    for name in frames:
        golden = pd.read_csv(GOLDEN / city / label / f"{name}.csv", index_col="year")
        current = frames[name]
        assert list(current.columns) == list(golden.columns), f"{city} {label} {name}: columns differ"
        assert list(current.index) == list(golden.index), f"{city} {label} {name}: years differ"
        for col in golden.columns:
            np.testing.assert_allclose(current[col].to_numpy(), golden[col].to_numpy(), rtol=1e-9, atol=1e-12,
                                       err_msg=f"{city} {label} {name}.{col}")
