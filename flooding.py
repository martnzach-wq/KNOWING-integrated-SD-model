"""Flooding sub-model: port of the KNOWING SD flooding sub-model (Simile v1.0, Zenodo 10.5281/zenodo.18419877) with
an annual coupling to the city scale.

Event model (one design event per year, hourly input, Euler with step dt as the Simile run settings):
  rain on the simulation area -> roofs (retention up to roof_mm, downpipes into building tanks, overflow to the
  surface), grey and permeable surface -> surface water -> infiltration into the surface soil (permeable share),
  into the deep soil (permeable grey areas), drainage system (inflow scaled by maintenance), runoff (slope),
  ponding store (accumulation and release); optional sea inflow over the coast line.
  Output: surface water depth over the unbuilt area (m) and its peak over the event.

Annual coupling: the design event of each year is the reference event scaled by the climate driver (rain_scale,
e.g. the change of the annual maximum 3-day precipitation of a climate member) and lifted by sea_level_rise; the land
cover follows the levers (depaving, permeable grey areas, building tanks, roof retention, drainage maintenance).
City indicators, three modes:
  - elasticity (default): the SFINCS flooded areas of the reference state scaled with the ratio of the event peak
    depths, area(y) = area_ref * (peak(y) / peak_ref) ** elasticity;
  - volume curve (volume_ref_million_m3 set): the peak ratio scales the SFINCS flood volume of the reference state,
    measures with a SFINCS storage volume lower it by uptake * storage, and the flooded areas follow the SFINCS
    volume-area curve; sea-level rise adds area per metre (the event itself stays pluvial);
  - risk table (risk_table_csv set): no event model; damage, flooded area and volume per climate, configuration and
    return period of a domain model, interpolated linearly between the reference and the future climate and between
    the configuration without and with each measure; expected annual damage over the return periods.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import interpolation
import pandas as pd


def series_value(points: dict, year: int, neutral: float) -> float:
    """Value of a lever series in a year: interpolated between keyframes (`interpolation`), flat outside; empty = neutral."""
    if not points:
        return neutral
    ys = sorted(int(y) for y in points)
    return float(interpolation.interp(year, ys, [float(points[y] if y in points else points[str(y)]) for y in ys]))


@dataclass
class EventParameters:
    """Parameters of the Simile model; defaults are the values of the published file (v1.0)."""

    area_m2: float = 73312.0  # Simulation Area
    permeable: float = 0.45  # permeable soil surface share (fn210: 0.45 + Depaving)
    grey: float = 0.33  # grey surface share (fn211: 0.33 - Depaving)
    buildings: float = 0.22
    depaving: float = 0.0  # share of the area moved from grey to permeable (Simile 0-0.3)
    slope: float = 0.15  # slope %
    surface_soil_depth: float = 1.0  # m
    surface_soil_retention_max: float = 0.5  # max share of water in soil (v/v)
    surface_soil_permeability: float = 1.5  # fn202 (the variable is declared 0-1)
    deep_soil_depth: float = 1.0
    deep_soil_retention_max: float = 0.5
    deep_soil_permeability: float = 1.0  # fn101
    vegetation: float = 0.5  # 0 bare soil, 0.3 grass, 0.6 shrubland, 1 forest
    evp: float = 0.1
    deep_percolation_rate: float = 0.5
    deep_et_factor: float = 0.3
    runoff_r: float = 0.23
    runoff_f: float = 1.4
    accumulation_a: float = 0.01
    deaccumulation_b: float = 0.006
    drainage_maintenance: float = 0.0  # fn105 = 0.75 * 0
    average_drainage_flow: float = 0.001  # m3 per m2 grey area and time step
    drainage_capacity_factor: float = 10.0  # max capacity = max drainage flow x 10
    permeable_grey: float = 0.0  # share of grey areas made permeable (fn216)
    grey_permeability: float = 0.5  # fn117
    roof_mm: float = 2.0  # roofs capacity in mm
    tank_m3: float = 0.0  # building tanks max capacity
    average_downpipe_flow: float = 0.00011  # m3 per m2 building area and time step
    coastline_m: float = 0.0  # fn104
    coast_height_m: float = 0.5
    sea_coeff: float = 0.0025  # s


def simulate_event(rain_mm_h, sea_level_m=None, p: EventParameters | None = None, dt: float = 0.1,
                   duration: float | None = None) -> pd.DataFrame:
    """One event of the Simile model. rain_mm_h and sea_level_m are per time unit (hour), read at floor(t).
    Returns the stocks (m3) and the surface water depth over the unbuilt area (m) at every step."""
    p = p or EventParameters()
    rain = np.asarray(rain_mm_h, float)
    sea = np.zeros_like(rain) if sea_level_m is None else np.asarray(sea_level_m, float)
    T = float(len(rain)) if duration is None else float(duration)
    A = p.area_m2
    perm, grey, bld = p.permeable + p.depaving, p.grey - p.depaving, p.buildings
    mssc = perm * A * p.surface_soil_depth * p.surface_soil_retention_max
    ssr = mssc * 0.5
    mdc = A * p.deep_soil_depth * p.deep_soil_retention_max
    dsr = mdc * 0.5
    roofs_cap = p.roof_mm * bld * A / 1000.0
    max_dp = p.average_downpipe_flow * bld * A
    max_dr = grey * A * p.average_drainage_flow
    dr_cap = max_dr * p.drainage_capacity_factor
    etr = p.evp * p.vegetation
    detr = etr * p.deep_et_factor
    m = p.drainage_maintenance
    sw = dr = tk = rf = acc = 0.0
    ss, ds = ssr * 0.5, dsr * 0.5
    n = int(round(T / dt))
    rows = np.empty((n + 1, 9))
    for k in range(n + 1):
        t = k * dt
        i = min(int(np.floor(t + 1e-9)), len(rain) - 1)
        rows[k] = (t, (sw + acc) / (A * (grey + perm)), sw, dr, rf, tk, ss, ds, acc)
        if k == n:
            break
        rm3 = rain[i] * A / 1000.0
        sea_in = max(0.0, sea[i] - p.coast_height_m) * p.coastline_m * p.sea_coeff
        roof_over = max(0.0, rf - roofs_cap)
        dr_over = max(0.0, dr - dr_cap)
        deacc = acc * p.deaccumulation_b
        dr_in = max(0.0, sw * (grey / (perm + grey)) * max_dr * m * (1 - dr / dr_cap)) if dr_cap > 0 else 0.0
        infil = max(0.0, perm / (perm + grey) * sw * p.surface_soil_permeability * (1 - ss / mssc))
        g_inf = max(0.0, sw * p.deep_soil_permeability * p.grey_permeability * (grey * p.permeable_grey)
                    * (1 - ds / mdc))
        runoff = sw ** p.runoff_f * p.runoff_r * p.slope
        accum = sw * p.accumulation_a
        tk_over = max(0.0, tk - p.tank_m3)
        dp = min(rf, max_dp)
        urb_dis = max(0.0, (tk - p.tank_m3) * m)
        dr_out = min(dr, max_dr * m)
        deep_inf = max(0.0, (ss - ssr) * p.deep_soil_permeability * (1 - ds / mdc))
        et = max(0.0, ss * etr)
        dperc = max(0.0, (ds - dsr) * p.deep_percolation_rate)
        det = max(0.0, ds * detr)
        sw += dt * (sea_in + rm3 * (grey + perm) + roof_over + dr_over + deacc - dr_in - infil - g_inf - runoff - accum)
        rf += dt * (rm3 * bld + tk_over - dp - roof_over)
        tk += dt * (dp - tk_over - urb_dis)
        dr += dt * (urb_dis + dr_in - dr_out - dr_over)
        ss += dt * (infil - deep_inf - et)
        ds += dt * (deep_inf + g_inf - dperc - det)
        acc += dt * (accum - deacc)
    return pd.DataFrame(rows, columns=["t", "depth_m", "surface", "drainage", "roofs", "tanks", "surface_soil",
                                       "deep_soil", "ponded"])


def peak_depth(rain_mm_h, sea_level_m=None, p: EventParameters | None = None, dt: float = 0.1) -> float:
    """Peak surface water depth (m) of one event."""
    return float(simulate_event(rain_mm_h, sea_level_m, p, dt).depth_m.max())


def load_event(path: str) -> tuple[np.ndarray, np.ndarray | None]:
    """Design event table (index; Scenario; time (h); rain (mm/h); average sea level (m)), as the Simile input."""
    d = pd.read_csv(path, sep=";")
    sea = d.iloc[:, 4].to_numpy(float) if d.shape[1] > 4 else None
    return d.iloc[:, 3].to_numpy(float), sea


def event_parameters(fl, year: int, pi: float = 1.0) -> EventParameters:
    """Event parameters of a FloodingConfig in a year: the base parameters with the lever values of that year, each
    at its value without the measure + pi x (path - that value)."""
    import dataclasses

    base = fl.event or EventParameters()

    def lever(path, neutral):
        return neutral + pi * (series_value(path, year, neutral) - neutral)

    tank0 = base.tank_m3 / base.area_m2 * 1e4
    return dataclasses.replace(
        base,
        depaving=lever(fl.depaving, base.depaving),
        permeable_grey=lever(fl.permeable_grey, base.permeable_grey),
        tank_m3=lever(fl.tank_m3_per_ha, tank0) * base.area_m2 / 1e4,
        roof_mm=lever(fl.roof_mm, base.roof_mm),
        drainage_maintenance=lever(fl.drainage_maintenance, base.drainage_maintenance),
    )


@interpolation.follows_city
def run_flooding(city, years=range(2019, 2051), pi: float = 1.0) -> pd.DataFrame:
    """Annual flooding indicators of a city with a FloodingConfig (city.flooding); the measure paths (event levers
    and the uptake of SFINCS measures) are pathway paths and scale with the scenario PI, the climate inputs do not."""
    fl = city.flooding
    if fl.risk_table_csv is not None:
        return run_risk_table(fl, years, pi)
    rain, sea = load_event(fl.event_csv)
    ref = peak_depth(rain, sea, fl.event or EventParameters(), fl.dt)
    rows = []
    for y in years:
        p = event_parameters(fl, y, pi)
        scale = series_value(fl.rain_scale, y, 1.0)
        lift = series_value(fl.sea_level_rise_m, y, 0.0)
        pk = peak_depth(rain * scale, None if sea is None else sea + lift, p, fl.dt)
        row = {"year": y, "flood_event_rain_mm": float(rain.sum() * scale), "flood_peak_depth_mm": pk * 1000}
        if fl.volume_ref_million_m3 is None:
            ratio = (pk / ref) ** fl.elasticity if ref > 0 else 1.0
            row |= {"flood_area_km2": fl.area_ref_km2 * ratio, "flood_area_30cm_km2": fl.area_30cm_ref_km2 * ratio}
        else:
            vol = fl.volume_ref_million_m3 * (pk / ref if ref > 0 else 1.0)
            for name, storage in fl.measure_storage_million_m3.items():
                vol -= pi * series_value(fl.measure_uptake.get(name, {}), y, 0.0) * storage
            vol = max(vol, 0.0)
            row |= {"flood_volume_million_m3": vol,
                    "flood_area_km2": _curve(fl.area_curve, vol) + fl.sea_area_km2_per_m * lift,
                    "flood_area_30cm_km2": _curve(fl.area_30cm_curve, vol) + fl.sea_area_30cm_km2_per_m * lift}
        row["flood_depaving"] = p.depaving
        rows.append(row)
    return pd.DataFrame(rows).set_index("year")


def _curve(points: dict, x: float) -> float:
    """Piecewise-linear curve through (0, 0) and the given points; linear extrapolation beyond the last point."""
    xs = np.array([0.0] + sorted(float(k) for k in points))
    ys = np.array([0.0] + [float(points[k]) for k in sorted(points, key=float)])
    if x <= xs[-1]:
        return float(np.interp(x, xs, ys))
    return float(ys[-1] + (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]) * (x - xs[-1]))


def expected_annual_damage(return_periods, damages) -> float:
    """Expected annual damage: trapezoid over the exceedance probability 1/T between the modelled return periods, and
    the damage of the rarest event for all rarer events; events more frequent than the shortest return period add
    nothing."""
    order = np.argsort(np.asarray(return_periods, float))
    p = 1.0 / np.asarray(return_periods, float)[order]
    d = np.asarray(damages, float)[order]
    return float(np.sum((p[:-1] - p[1:]) * (d[:-1] + d[1:]) / 2) + p[-1] * d[-1])


RISK_COLUMNS = ("damage_eur", "area_km2", "volume_million_m3")


def run_risk_table(fl, years=range(2019, 2051), pi: float = 1.0) -> pd.DataFrame:
    """Risk-table mode of a FloodingConfig: state = reference climate and configuration, moved by the climate weight
    w(y) towards the future climate and by the uptake u_i(y) = PI x measure_uptake of each measure towards its
    configuration, the measure effect taken at the same climate weight."""
    t = pd.read_csv(fl.risk_table_csv, dtype={"climate": str, "configuration": str})

    def state(climate: str, configuration: str) -> pd.DataFrame:
        s = t[(t.climate == climate) & (t.configuration == configuration)]
        if s.empty:
            raise ValueError(f"risk table has no rows for climate {climate!r}, configuration {configuration!r}")
        return s.set_index("return_period").sort_index()[list(RISK_COLUMNS)]

    def mixed(mix: dict, configuration: str) -> pd.DataFrame:
        return sum(share * state(c, configuration) for c, share in mix.items())

    c0, k0 = fl.risk_climate_ref, fl.risk_configuration_ref
    future = fl.risk_climate_future or c0
    mix = {future: 1.0} if isinstance(future, str) else {str(c): float(s) for c, s in future.items()}
    if abs(sum(mix.values()) - 1.0) > 1e-9:
        raise ValueError(f"risk_climate_future shares must add up to 1: {mix}")
    off = mix == {c0: 1.0}
    base = {"ref": state(c0, k0), "future": mixed(mix, k0)}
    delta = {(e, name): (state(c0, k) if e == "ref" else mixed(mix, k)) - base[e]
             for e in base for name, k in fl.risk_measures.items()}
    rp = fl.risk_report_return_period
    rows = []
    for y in years:
        w = 0.0 if off else series_value(fl.risk_climate_weight, y, 0.0)
        v = (1 - w) * base["ref"] + w * base["future"]
        row = {"year": y, "flood_climate_weight": w}
        for name in fl.risk_measures:
            u = pi * series_value(fl.measure_uptake.get(name, {}), y, 0.0)
            v = v + u * ((1 - w) * delta[("ref", name)] + w * delta[("future", name)])
            row[f"flood_uptake_{name}"] = u
        row |= {"flood_ead_million_eur": expected_annual_damage(v.index, v.damage_eur) / 1e6,
                "flood_damage_million_eur": float(v.damage_eur.loc[rp]) / 1e6,
                "flood_area_km2": float(v.area_km2.loc[rp]),
                "flood_volume_million_m3": float(v.volume_million_m3.loc[rp])}
        rows.append(row)
    return pd.DataFrame(rows).set_index("year")
