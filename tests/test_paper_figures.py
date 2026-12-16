"""scripts/make_paper_figures.py draws Figures 1-5 of the paper from the committed paper/*.csv files."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

mpf = pytest.importorskip("make_paper_figures")


def test_writes_ten_files(tmp_path):
    files = mpf.make_all(ROOT / "paper", tmp_path)
    assert len(files) == 10
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(p.name for p in files)
    assert all(p.stat().st_size > 1000 for p in files)


def test_abm_targets_from_the_export():
    s = mpf.abm_car_share("tallinn")
    assert s["reference"][2019] == s["all measures"][2019]
    assert s["reference"][2050] == pytest.approx(51.76, abs=0.005)
    assert s["all measures"][2050] == pytest.approx(29.87, abs=0.005)


def test_fig5_alternatives(tmp_path):
    files = mpf.make_alternatives(ROOT / "paper", tmp_path)
    assert len(files) == 6
    assert all(p.stat().st_size > 1000 for p in files)
