"""
energy_demand.py

Reads the MAED-City CETS lookup table (EN_MEADCityInput.xlsx) and combines
it with the mobility submodel's transport distance output to produce final
energy demand by sector, 2019-2050.

Architecture decision (confirmed explicitly):
    - All non-transport CETS rows (household heating/cooling/other,
      manufacturing, agriculture, construction, services, industry) are
      read as-is from the XLSX via linear interpolation between keyframe
      years -- this mirrors Vensim's GET XLS LOOKUP behaviour.
    - The four transport distance rows (Dist car fuel Tr, Dist eletr Tr,
      Dist publ Tr, Dist other Tr) in the STATIC XLSX are NOT used for
      energy computation. They represent the standalone (pre-mobility-
      coupling) demand model's own placeholder assumptions (e.g. zero EV
      distance throughout) and are superseded by the mobility submodel's
      dynamic, PI-dependent output once the two submodels are integrated.
    - Transport final energy (EN_Cars fuels/electr, EN_Publ trans electr,
      EN_Other fuels) is RECOMPUTED from mobility output x city-specific
      conversion factors (kWh/km or kWh/pkm), evidence-based and sourced
      per city -- the XLSX's own EN_finE_conv_* rows are not used because
      they were found to be internally inconsistent with the XLSX's own
      EN_Cars fuels/electr rows (back-calculated circular dependency, the
      same issue flagged in project history for Granollers).
"""

from __future__ import annotations
import numpy as np

import interpolation
import openpyxl
from city_config import CityConfig, YEARS


CETS_ROWS = {
    "freight_fossil": "EN_freight_tr_fuels",
    "freight_electric": "EN_freight Tr electr",
    "freight_other": "EN_freight Tr_other",
    "hh_heating_biomass": "EN_finEN_hh_space heating_Biomass",
    "hh_heating_solar": "EN_finEN_hh_space heating_Solar",
    "hh_heating_dh": "EN_finEN_hh_space heating_DH",
    "hh_heating_electric": "EN_finEN_hh_space heating_electr",
    "hh_heating_fossil": "EN_finEN_hh_space heating_fossil fuel",
    "hh_cooling_electric": "EN_finEN_hh_cooling_ac_electr",
    "hh_other_biomass": "EN_finEN_hh_other_Biomass",
    "hh_other_solar": "EN_finEN_hh_other_Solar",
    "hh_other_dh": "EN_finEN_hh_other_DH",
    "hh_other_electric": "EN_finEN_hh_other_electr",
    "hh_other_fossil": "EN_finEN_hh_other_fossil fuel",
    "manufacturing": "EN_finEN_Manufacturing",
    "agriculture": "EN_finEN_Agriculture",
    "construction": "EN_finEN_Construction",
    "service_total_legacy": "EN_finEN_Service",  # superseded by split rows below where available
    "population": "Population",
    "service_electric": "EN_finEN_Service electr",
    "service_dh": "EN_finEN_Service DH",
    "industry_electric": "EN_finEN_Industry_elctr",
    "industry_dh": "EN_finEN_Industry_DH",
    "service_fossil": "EN_finEN_Service fossil",
    "industry_fossil": "EN_finEN_Industry fossil",
    # optional carrier rows (South Westphalia); zero where a city file lacks them
    "transport_other": "EN_Other fuels",
    "service_biofuel": "EN_finEN_Service biofuel",
    "service_solar": "EN_finEN_Service solar",
    "industry_biofuel": "EN_finEN_Industry biofuel",
    "industry_h2": "EN_finEN_Industry H2",
}

KEYFRAME_YEARS = [2019, 2025, 2027, 2030, 2035, 2040, 2045, 2050]


def _read_cets_sheet(xlsx_path: str, sheet_name: str = "CETS") -> dict:
    """Read all labelled rows from the CETS sheet into {label: [values]}."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb[sheet_name]
    data = {}
    for row in ws.iter_rows(values_only=True):
        label = row[0]
        if label is None:
            continue
        values = [v for v in row[1:1 + len(KEYFRAME_YEARS)]]
        data[label] = values
    return data


def _interp_to_annual(keyframe_values, years=YEARS):
    return interpolation.interp(years, KEYFRAME_YEARS, keyframe_values)


class TallinnConversionFactors:
    """
    Evidence-based transport energy conversion factors for Tallinn /
    Estonia, replacing the internally-inconsistent EN_finE_conv_* rows in
    the static XLSX.

    Sources (web research, documented inline):
      - car fossil: Estonia new-car fuel consumption is on the higher end
        of the EU (>6 l/100km, ODYSSEE-MURE 2023); fleet average (incl.
        older vehicles) assumed ~1.3x new-car figure -> 7.8 l/100km,
        blended petrol/diesel energy content ~9.6 kWh/l
        => ~0.75 kWh/km
      - car electric: cold-climate annual-average EV consumption (emobpy
        empirical study, Nordic-representative) 22.2 kWh/100km
        (20.7 summer / 23.6 winter) => 0.222 kWh/km
      - public transport internal (tram/trolleybus/bus, Tallinn fleet,
        fare-free since 2013): blended 0.040 kWh/pkm (tram 0.047,
        electric bus 0.033 kWh/km per passenger, generic urban-transport
        efficiency study)
      - public transport origin-destination (Elron commuter rail):
        0.050 kWh/pkm (modern electric train, generic efficiency study)
      - freight: NOT recomputed from mobility (freight has no submodel
        coupling in this framework); freight rows are read as-is from the
        CETS sheet, consistent with the Granollers precedent of treating
        freight electrification trajectories with separate fleet-stock
        logic rather than the same per-pkm conversion approach.
    """
    car_fossil_kwh_per_km = 0.749
    car_electric_kwh_per_km = 0.222
    pt_internal_kwh_per_pkm = 0.040
    pt_od_kwh_per_pkm = 0.050
    other_transport_kwh_per_km = 0.10  # placeholder for "other" (motorcycles etc.), low share


@interpolation.follows_city
def run_energy_demand(city: CityConfig, mobility_results: dict,
                       pkm_method: str = "centroid",
                       conversion_factors=TallinnConversionFactors):
    """
    mobility_results: output of mobility.run_mobility(city, pi_scenario)
    Returns a dict of annual final-energy series (GWh) by category.
    """
    raw = _read_cets_sheet(city.energy_demand.xlsx_path, city.energy_demand.sheet_name)

    overrides = getattr(city.energy_demand, "overrides", {}) or {}
    edc = city.energy_demand
    pi = float(mobility_results.get("pi", 1.0))
    years = np.asarray(YEARS)

    def group_of(key):
        if key.startswith("hh_"):
            return "households"
        if key.startswith("service"):
            return "services"
        if key in ("manufacturing", "agriculture", "construction") or key.startswith("industry"):
            return "industry"
        if key.startswith("freight"):
            return "freight"
        return "transport_other" if key == "transport_other" else None

    def intensity(group):
        series_ = (getattr(edc, "policy_energy", {}) or {}).get(group)
        if not series_:
            return np.full(len(YEARS), pi)
        pts = sorted(series_.items())
        return pi * interpolation.interp(years, [y for y, _ in pts], [v for _, v in pts])

    def bau_of(key, cets, growth):
        """Reference trajectory of a row: the 2019 row grown at the group rate, or the CETS row times its BAU ratio."""
        ratio = (getattr(edc, "bau_row_ratio", {}) or {}).get(key)
        if ratio:
            pts = sorted({YEARS[0]: 1.0, **ratio}.items())
            return cets * interpolation.interp(years, [y for y, _ in pts], [v for _, v in pts])
        return cets[0] * (1 + growth) ** (years - YEARS[0])

    def bau_cets(key):
        """Reference and CETS row of a CETS key (None for overridden or missing rows, or groups without BAU)."""
        label = CETS_ROWS[key]
        if label in overrides or label not in raw:
            return None
        cets = _interp_to_annual(raw[label])
        growth = (getattr(edc, "bau_growth", {}) or {}).get(group_of(key))
        if growth is None:
            return None
        return bau_of(key, cets, growth), cets

    split = getattr(edc, "lever_split", None) or {}
    split_rows = {}  # group -> {key: (bau, cets)} of the rows the volume / mix split acts on
    for g in split:
        rows = {k: bau_cets(k) for k in CETS_ROWS if group_of(k) == g}
        split_rows[g] = {k: v for k, v in rows.items() if v is not None}

    def series(key):
        label = CETS_ROWS[key]
        if label in overrides:
            pts = sorted(overrides[label].items())
            return interpolation.interp(YEARS, [y for y, _ in pts], [v for _, v in pts])
        if label not in raw:
            return np.zeros(len(YEARS))
        cets = _interp_to_annual(raw[label])
        group = group_of(key)
        growth = (getattr(edc, "bau_growth", {}) or {}).get(group)
        if growth is None:
            return cets
        # energy lever (D2.4 Table 14, D58): reference trajectory with the 2019 carrier shares, moved towards
        # the CETS row by the policy intensity
        bau = bau_of(key, cets, growth)
        if group in split and key in split_rows[group]:
            # volume / carrier-mix split of the gap (lever_split): exact linear path with both multiples at 1
            rows = split_rows[group].values()
            B = sum(r[0] for r in rows)
            C = sum(r[1] for r in rows)
            sB = np.divide(bau, B, out=np.zeros(len(YEARS)), where=B > 0)
            sC = np.divide(cets, C, out=np.zeros(len(YEARS)), where=C > 0)
            mv, mm = float(split[group].get("volume", 1.0)), float(split[group].get("mix", 1.0))
            tm = float(split[group].get("mix_tempo", 1.0))
            if tm != 1.0:
                # carrier mix of the CETS path brought forward (tempo > 1) or delayed: the shares of year
                # 2019 + (t - 2019) x tempo, held at the last year's mix
                yy = np.asarray(YEARS, dtype=float)
                sC = np.interp(np.minimum(yy[-1], yy[0] + (yy - yy[0]) * tm), yy, sC)
            return bau + intensity(group) * (mv * (C - B) * sC + mm * B * (sC - sB))
        return bau + intensity(group) * (cets - bau)

    out = {"years": np.array(YEARS), "pi": pi}

    # --- Non-transport sectors: read as-is from XLSX ---
    out["hh_heating_biomass"] = series("hh_heating_biomass")
    out["hh_heating_solar"] = series("hh_heating_solar")
    out["hh_heating_dh"] = series("hh_heating_dh")
    out["hh_heating_electric"] = series("hh_heating_electric")
    out["hh_heating_fossil"] = series("hh_heating_fossil")
    out["hh_cooling_electric"] = series("hh_cooling_electric")
    # cooling scales with the CDD of the run relative to MAED-City's CETS CDD (full pathway)
    mc = mobility_results.get("microclimate")
    if mc is not None:
        out["hh_cooling_electric"] = out["hh_cooling_electric"] * mc["cdd"] / mc["cdd_cets"]
        out["cooling_degree_days"] = mc["cdd"]
    out["hh_other_biomass"] = series("hh_other_biomass")
    out["hh_other_solar"] = series("hh_other_solar")
    out["hh_other_dh"] = series("hh_other_dh")
    out["hh_other_electric"] = series("hh_other_electric")
    out["hh_other_fossil"] = series("hh_other_fossil")
    out["manufacturing"] = series("manufacturing")
    out["agriculture"] = series("agriculture")
    out["construction"] = series("construction")
    out["service_electric"] = series("service_electric")
    out["service_dh"] = series("service_dh")
    out["service_fossil"] = series("service_fossil")
    out["industry_electric"] = series("industry_electric")
    out["industry_dh"] = series("industry_dh")
    out["industry_fossil"] = series("industry_fossil")
    out["service_biofuel"] = series("service_biofuel")
    # --- climate response of space heating (heating degree days of the run against the reference) ---
    hdd_path = getattr(edc, "heating_degree_days_trajectory", None) or {}
    ref = edc.hdd_reference
    if hdd_path and (ref if not isinstance(ref, dict) else ref):

        def path(d):
            pts = sorted(d.items())
            return interpolation.interp(years, [y for y, _ in pts], [v for _, v in pts])

        hdd = path(hdd_path)
        f = hdd / (path(ref) if isinstance(ref, dict) else ref)
        for k in ("hh_heating_biomass", "hh_heating_solar", "hh_heating_dh", "hh_heating_electric",
                  "hh_heating_fossil"):
            out[k] = out[k] * f
        fs = 1 + edc.hdd_services_heating_share * (f - 1)
        for k in ("service_electric", "service_dh", "service_fossil", "service_biofuel"):
            out[k] = out[k] * fs
        out["heating_degree_days"] = hdd
    out["service_solar"] = series("service_solar")
    out["industry_biofuel"] = series("industry_biofuel")
    out["industry_h2"] = series("industry_h2")
    # hydrogen demand of the run and of the full CETS pathway (the energy supply couples electrolysis to their ratio)
    out["ED_CoreH2Demand"] = out["industry_h2"]
    out["ED_CoreH2Demand_cets"] = (
        _interp_to_annual(raw[CETS_ROWS["industry_h2"]]) if CETS_ROWS["industry_h2"] in raw else np.zeros(len(YEARS))
    )
    out["population"] = series("population")

    # --- Freight: read as-is (no mobility-submodel coupling for freight) ---
    out["freight_fossil"] = series("freight_fossil")
    out["freight_electric"] = series("freight_electric")
    out["freight_other"] = series("freight_other")

    # --- Passenger transport: RECOMPUTED from mobility submodel output ---
    if pkm_method not in mobility_results:
        pkm_method = "centroid"
    mob = mobility_results[pkm_method]
    pop = out["population"]

    car_fossil_km_cap = mob["dist_car_fossil_km_cap_yr"]
    car_electric_km_cap = mob["dist_car_electric_km_cap_yr"]
    pt_km_cap = mob["dist_pt_km_cap_yr"]
    active_km_cap = mob["dist_active_km_cap_yr"]

    cf = conversion_factors
    te = getattr(city, "transport_energy", None)
    if te is not None and "dist_car_od_share" in mob:  # GPC induced activity: OD trips counted with od_energy_share
        car_scale = 1 - (1 - te.od_energy_share) * mob["dist_car_od_share"]
        pt_scale = 1 - (1 - te.od_energy_share) * mob["dist_pt_od_share"]
        car_fossil_km_cap = car_fossil_km_cap * car_scale
        car_electric_km_cap = car_electric_km_cap * car_scale
        pt_km_cap = pt_km_cap * pt_scale
    if te is not None:  # city-specific: car + passenger km -> vehicle km -> energy
        if getattr(te, "vkm_from_driver_km", False):  # vehicle km = car-driver km (occupancy from the mode choice)
            car_fossil_km_cap = car_fossil_km_cap * mob["car_driver_share"]
            car_electric_km_cap = car_electric_km_cap * mob["car_driver_share"]
            lf = 1.0
        else:
            lf = te.load_factor
        eff = getattr(te, "car_fossil_efficiency_index", None) or {}
        if eff:
            car_fossil_km_cap = car_fossil_km_cap * interpolation.interp(years, sorted(eff), [eff[y] for y in sorted(eff)])
        out["transport_car_fossil"] = car_fossil_km_cap * pop * te.car_fossil_kwh_per_vkm / lf / 1e6
        out["transport_car_electric"] = car_electric_km_cap * pop * te.car_electric_kwh_per_vkm / lf / 1e6
        cf = te
    else:
        out["transport_car_fossil"] = car_fossil_km_cap * pop * cf.car_fossil_kwh_per_km / 1e6  # GWh
        out["transport_car_electric"] = car_electric_km_cap * pop * cf.car_electric_kwh_per_km / 1e6
    # PT: approximate split internal/OD by the mobility model's own internal/OD
    # PT mode share -- using a single blended factor for simplicity here,
    # weighted toward the internal (tram/bus) rate since the bulk of
    # passenger-km in the aggregate dist_pt_km_cap_yr series is internal
    # trips (see mobility.py modal split output for the precise internal/OD
    # breakdown if a finer split is later required).
    pt_factor_blended = 0.6 * cf.pt_internal_kwh_per_pkm + 0.4 * cf.pt_od_kwh_per_pkm
    out["transport_pt_electric"] = pt_km_cap * pop * pt_factor_blended / 1e6
    # other passenger transport fuels (aviation, buses, LPG; MAED-City "EN_Other fuels"), exogenous like freight
    out["transport_other"] = series("transport_other")
    # biofuel and hydrogen blending of the non-electric passenger transport fuels
    te_cfg = getattr(city, "transport_energy", None)
    blend = (
        interpolation.interp(YEARS, sorted(te_cfg.non_fossil_fuel_share), [te_cfg.non_fossil_fuel_share[y] for y in sorted(te_cfg.non_fossil_fuel_share)])
        if te_cfg is not None and te_cfg.non_fossil_fuel_share
        else np.zeros(len(YEARS))
    )
    # "other" fuels are mostly aviation and stay fossil; the blend applies to car fuels
    out["transport_other_renewable"] = np.zeros(len(YEARS))
    out["transport_car_renewable_fuel"] = out["transport_car_fossil"] * blend
    out["transport_car_fossil"] = out["transport_car_fossil"] * (1 - blend)

    out["transport_active_km_cap"] = active_km_cap  # informational, zero energy

    # --- household cooling from the AC share of the heat-health submodel, where the city sets it ---
    hhc = getattr(city, "heat_health", None)
    if hhc is not None and hhc.ac_kwh_per_household > 0:
        import heat_health

        cdd = mc["cdd"] if mc is not None else np.full(len(YEARS), city.mobility.cooling_degree_days)
        pop = np.asarray(out["population"], float)
        cool = heat_health.cooling_electricity(city, years, pop, cdd)
        if hhc.cooling_booked_in:
            ia = int(np.where(years == hhc.cooling_anchor_year)[0][0])
            booked = np.where(years <= hhc.cooling_anchor_year, cool, cool[ia] * pop / pop[ia])
            out[hhc.cooling_booked_in] = out[hhc.cooling_booked_in] - booked
        out["hh_cooling_electric"] = cool

    # --- Totals ---
    out["total_hh_heating"] = (out["hh_heating_biomass"] + out["hh_heating_solar"]
                                + out["hh_heating_dh"] + out["hh_heating_electric"]
                                + out["hh_heating_fossil"])
    out["total_hh_other"] = (out["hh_other_biomass"] + out["hh_other_solar"]
                              + out["hh_other_dh"] + out["hh_other_electric"]
                              + out["hh_other_fossil"])
    out["total_households"] = out["total_hh_heating"] + out["total_hh_other"] + out["hh_cooling_electric"]
    # MAED convention (IAEA MAED-2 manual): the industry sector is agriculture, construction,
    # mining and manufacturing; the sector rows hold the totals and the Industry_* rows the
    # carrier split used for electricity demand and fossil emissions. The total therefore
    # counts the sector rows only (adding the carrier rows counted industry twice).
    out["total_industry"] = out["manufacturing"] + out["agriculture"] + out["construction"]
    out["total_services"] = (out["service_electric"] + out["service_dh"] + out["service_fossil"]
                             + out["service_biofuel"] + out["service_solar"])
    out["total_transport"] = (out["transport_car_fossil"] + out["transport_car_electric"]
                               + out["transport_pt_electric"] + out["transport_other"]
                               + out["transport_other_renewable"] + out["transport_car_renewable_fuel"]
                               + out["freight_fossil"] + out["freight_electric"] + out["freight_other"])
    out["total_final_energy"] = (out["total_households"] + out["total_industry"]
                                  + out["total_services"] + out["total_transport"])

    # --- Aggregate by carrier (feeds ED CoreElectricityDemand / ED CoreHeatDemand
    # for the energy supply submodel) ---
    out["ED_CoreElectricityDemand"] = (
        out["hh_heating_electric"] + out["hh_cooling_electric"] + out["hh_other_electric"]
        + out["service_electric"] + out["industry_electric"]
        + out["transport_car_electric"] + out["transport_pt_electric"] + out["freight_electric"]
    )
    out["ED_CoreHeatDemand"] = out["hh_heating_dh"] + out["hh_other_dh"] + out["service_dh"] + out["industry_dh"]

    return out


if __name__ == "__main__":
    from city_config import TALLINN
    from mobility import run_mobility

    mob = run_mobility(TALLINN, pi_scenario=1.0)
    ed = run_energy_demand(TALLINN, mob, pkm_method="centroid")
    idx = [0, 11, 21, 31]
    print("Years:", ed["years"][idx])
    print("Total final energy (GWh):", np.round(ed["total_final_energy"][idx], 1))
    print("  households:", np.round(ed["total_households"][idx], 1))
    print("  industry:", np.round(ed["total_industry"][idx], 1))
    print("  services:", np.round(ed["total_services"][idx], 1))
    print("  transport:", np.round(ed["total_transport"][idx], 1))
    print("ED_CoreElectricityDemand:", np.round(ed["ED_CoreElectricityDemand"][idx], 1))
    print("ED_CoreHeatDemand:", np.round(ed["ED_CoreHeatDemand"][idx], 1))
