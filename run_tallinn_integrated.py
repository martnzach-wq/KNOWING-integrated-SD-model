"""
run_tallinn_integrated.py

Kept for existing call sites: runs Tallinn at PI = 0 (BAU) and PI = 1 through scripts/run_model.py and writes
the sub-model CSVs to outputs/tallinn_pi0 and outputs/tallinn_pi1. Use scripts/run_model.py directly for other
cities and policy intensities. The former Tallinn report (pkm-method comparison and the embedded Granollers v8
checkpoints) is in the git history up to commit dedef08.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from run_model import main  # noqa: E402

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "outputs"
    for pi in ("0", "1"):
        main(["--city", "tallinn", "--pi", pi, "--out", str(out / f"tallinn_pi{pi}")])
