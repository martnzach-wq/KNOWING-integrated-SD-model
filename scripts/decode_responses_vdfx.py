"""
Readable table of the behaviour data set Responses.vdfx (Behaviour sub-model, Zenodo concept DOI
10.5281/zenodo.18421708): HB ProbabilityMatrix[intervention, coping type, response type].

Vensim .vdfx is an undocumented binary format. In Responses.vdfx, which holds one constant per element, the values
are 420 records of a 3-byte marker (01 00 01) followed by a little-endian float64, in the order of the subscripts
with response type varying fastest. Checks: exactly 14 x 6 x 5 records followed by the end marker, and the
probabilities of the five response types add up to 1 for every intervention and coping type. The element order
of intervention is that of the subscript names in the file (from Responses.xlsx, sheet Interventions, A1:A14);
coping type and response type are in the order of Submodel_Behaviour_v3.mdl.

    python scripts/decode_responses_vdfx.py Responses.vdfx [out.csv]

Writes behaviour_responses.csv (one row per intervention and coping type, one column per response type).
"""

from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

import numpy as np
import pandas as pd

COPING = ["Active Antagonists", "Beneficent Believers", "Concerned Compliers", "Doubting Distressed",
          "Empathic Engagers", "Fierce Forerunners"]
RESPONSE = ["Compliance", "Protest", "Avoidance", "Workaround", "Counteraction"]
MARKER = b"\x01\x00\x01"
END = b"\x01\x00\xff"
N_INTERVENTION = 14


def interventions(b: bytes) -> list[str]:
    """Subscript names between the variable name and the coping types, in file order."""
    names = [s.decode("latin-1").strip('"') for s in re.findall(rb"[\x20-\x7e]{4,}", b)]
    start = names.index("HB ProbabilityMatrix") + 1
    out = [n for n in names[start:names.index("RANGE0")] if n not in COPING and n not in RESPONSE]
    if len(out) != N_INTERVENTION:
        raise ValueError(f"expected {N_INTERVENTION} interventions, found {out}")
    return out


def values(b: bytes) -> np.ndarray:
    n = N_INTERVENTION * len(COPING) * len(RESPONSE)
    starts = [m.start() for m in re.finditer(re.escape(MARKER), b)
              if all(b[m.start() + 11 * k:m.start() + 11 * k + 3] == MARKER for k in range(n))]
    if len(starts) != 1:
        raise ValueError(f"expected one block of {n} records, found {len(starts)}")
    o = starts[0]
    if b[o + 11 * n:o + 11 * n + 3] != END:
        raise ValueError("block not followed by the end marker")
    v = np.array([struct.unpack("<d", b[o + 11 * k + 3:o + 11 * k + 11])[0] for k in range(n)])
    a = v.reshape(N_INTERVENTION, len(COPING), len(RESPONSE))
    if np.abs(a.sum(axis=2) - 1).max() > 1e-9:
        raise ValueError("response probabilities do not add up to 1")
    return a


def table(path: Path) -> pd.DataFrame:
    b = path.read_bytes()
    a = values(b)
    idx = pd.MultiIndex.from_product([interventions(b), COPING], names=["intervention", "coping type"])
    return pd.DataFrame(a.reshape(-1, len(RESPONSE)), index=idx, columns=RESPONSE).reset_index()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    src = Path(argv[0])
    out = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[1] / "behaviour_responses.csv"
    df = table(src)
    df.to_csv(out, index=False, float_format="%.15g")
    print(f"{len(df)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
