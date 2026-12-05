"""behaviour_responses.csv (scripts/decode_responses_vdfx.py): HB ProbabilityMatrix of the Behaviour sub-model."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESPONSES = ["Compliance", "Protest", "Avoidance", "Workaround", "Counteraction"]


def test_behaviour_responses():
    d = pd.read_csv(ROOT / "behaviour_responses.csv")
    assert len(d) == 14 * 6
    assert d.groupby("intervention").size().eq(6).all()
    p = d[RESPONSES].to_numpy()
    assert (p > 0).all() and np.allclose(p.sum(axis=1), 1, atol=1e-12)
