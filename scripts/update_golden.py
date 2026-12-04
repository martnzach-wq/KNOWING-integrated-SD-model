"""
update_golden.py

Regenerates the regression baseline tests/golden/<city>/pi<0|1>/<sub-model>.csv for all demonstrators at
PI = 0 (BAU) and PI = 1 (full pathway), pkm method "mode_specific". Run it only for a deliberate change of
model behaviour, and commit the new golden files together with that change (explained in CHANGELOG.md).

Usage: python scripts/update_golden.py
"""

from __future__ import annotations

from pathlib import Path

from run_model import CITIES, run, write

GOLDEN = Path(__file__).resolve().parents[1] / "tests" / "golden"
PIS = {"pi0": 0.0, "pi1": 1.0}
PKM_METHOD = "mode_specific"


def main() -> int:
    for city in CITIES:
        for label, pi in PIS.items():
            write(run(city, pi, PKM_METHOD), GOLDEN / city / label)
            print(f"{city} {label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
