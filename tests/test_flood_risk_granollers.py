"""Flooding sub-model in risk-table mode: Granollers Congost runs of D3.4b (InfoWorks ICM).
Run: python -m pytest tests/test_flood_risk_granollers.py"""

import dataclasses
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import city_config as cc
import flooding as fl

FL = cc.GRANOLLERS_FLOODING
TABLE = pd.read_csv(FL.risk_table_csv, dtype={"climate": str, "configuration": str})


def _row(climate, configuration, rp=100):
    t = TABLE[(TABLE.climate == climate) & (TABLE.configuration == configuration) & (TABLE.return_period == rp)]
    return t.iloc[0]


def _run(pi=1.0, years=(2019,), **changes):
    city = dataclasses.replace(cc.GRANOLLERS, flooding=dataclasses.replace(FL, **changes))
    return fl.run_flooding(city, years=list(years), pi=pi)


def test_expected_annual_damage():
    # trapezoid 0.1 -> 0.01 and 0.01 -> 0.002, plus the rarest damage for p < 0.002
    ead = fl.expected_annual_damage([10, 100, 500], [1.0, 2.0, 4.0])
    assert ead == pytest.approx(0.09 * 1.5 + 0.008 * 3.0 + 0.002 * 4.0)
    assert fl.expected_annual_damage([500, 10, 100], [4.0, 1.0, 2.0]) == pytest.approx(ead)


def test_table_covers_the_scenarios_of_d34b():
    assert len(TABLE) == 18
    assert _row("r", "1").damage_eur == pytest.approx(25.889e6, rel=1e-4)
    assert _row("a", "1").damage_eur > _row("r", "1").damage_eur > _row("r", "2").damage_eur


def test_reference_state_reproduces_the_table():
    out = _run(pi=0.0, risk_climate_weight={})
    r1 = _row("r", "1")
    assert out.flood_damage_million_eur.iloc[0] == pytest.approx(r1.damage_eur / 1e6)
    assert out.flood_area_km2.iloc[0] == pytest.approx(r1.area_km2)
    assert out.flood_volume_million_m3.iloc[0] == pytest.approx(r1.volume_million_m3)


def test_measure_and_climate_end_points():
    measure = _run(pi=1.0, years=(2030,), risk_climate_weight={})
    assert measure.flood_damage_million_eur.iloc[0] == pytest.approx(_row("r", "2").damage_eur / 1e6)
    future = _run(pi=0.0, years=(2030,), risk_climate_weight={2019: 1.0})
    assert future.flood_damage_million_eur.iloc[0] == pytest.approx(_row("a", "1").damage_eur / 1e6)
    both = _run(pi=1.0, years=(2030,), risk_climate_weight={2019: 1.0})
    assert both.flood_volume_million_m3.iloc[0] == pytest.approx(_row("a", "2").volume_million_m3)


def test_pathway_lowers_damage_and_climate_raises_it():
    years = (2019, 2030, 2050)
    ref, path = _run(pi=0.0, years=years), _run(pi=1.0, years=years)
    assert (ref.flood_uptake_conecta_congost == 0).all()
    assert ref.flood_ead_million_eur.loc[2050] > ref.flood_ead_million_eur.loc[2019]
    assert path.flood_ead_million_eur.loc[2019] == pytest.approx(ref.flood_ead_million_eur.loc[2019])
    assert path.flood_ead_million_eur.loc[2050] < ref.flood_ead_million_eur.loc[2050]
    half = _run(pi=0.5, years=(2050,))
    mid = (ref.flood_ead_million_eur.loc[2050] + path.flood_ead_million_eur.loc[2050]) / 2
    assert half.flood_ead_million_eur.loc[2050] == pytest.approx(mid)


def test_off_by_default():
    assert cc.GRANOLLERS.flooding is None
    assert cc.NAPLES.flooding is None and cc.NAPLES_FLOODING.risk_table_csv is None


def test_climate_mix():
    """A mix of future climates is the share-weighted mean of the single climates (EAD and indicators are linear)."""
    years = (2030, 2050)
    a = _run(years=years, risk_climate_future="a")
    b = _run(years=years, risk_climate_future="b")
    mix = _run(years=years, risk_climate_future={"b": 0.31, "a": 0.69})
    for col in ("flood_ead_million_eur", "flood_damage_million_eur", "flood_area_km2", "flood_volume_million_m3"):
        assert mix[col].to_numpy() == pytest.approx(0.31 * b[col].to_numpy() + 0.69 * a[col].to_numpy())
    assert _run(years=years, risk_climate_future={"a": 1.0}).equals(a)
    with pytest.raises(ValueError):
        _run(risk_climate_future={"a": 0.5})
