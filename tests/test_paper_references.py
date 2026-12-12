"""docs/paper_references.md is reproducible offline from data/zenodo_metadata.json."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import make_paper_references as mpr  # noqa: E402


def test_metadata_covers_every_record():
    meta = json.loads(mpr.META.read_text(encoding="utf-8"))
    ids = {i for g in mpr.GROUPS for rid, used, _ in g for i in (rid, used) if i}
    assert ids <= set(meta)


def test_report_matches_committed_file():
    meta = json.loads(mpr.META.read_text(encoding="utf-8"))
    assert mpr.report(meta) == mpr.OUT.read_text(encoding="utf-8")
