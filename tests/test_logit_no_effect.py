"""Parameters without effect under the logit mode choice (scripts/logit_no_effect.py, issue #9)."""

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import logit_no_effect as lne  # noqa: E402

SCAN = lne.load()
CASES = [(city, f) for city, fields in SCAN.items() for f, kind in fields.items() if kind == "no effect under logit"]
KNOWN = {"mode_change_damping", "attr_offset", "attr_distinction", "mode_change_destination_weighting"}


def test_known_parameters_are_found():
    for city in SCAN:
        found = {f for c, f in CASES if c == city}
        assert KNOWN <= found, (city, KNOWN - found)


@pytest.mark.parametrize("city,field", CASES)
def test_no_effect_under_logit(city, field):
    assert lne.effect(city, field, "logit") is False
    assert lne.effect(city, field, "flow") is True


def test_provenance_column_follows_the_scan():
    names = {"Tallinn": "tallinn", "Granollers": "granollers", "Naples": "naples",
             "South Westphalia": "south_westphalia"}
    with open(ROOT / "docs" / "data_provenance.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["sub_model"] != "mobility" or r["city"] not in names:
                continue
            kind = SCAN[names[r["city"]]].get(r["parameter"], "")
            assert r["effect"] == (kind if kind.startswith("no effect") else ""), (r["city"], r["parameter"])
