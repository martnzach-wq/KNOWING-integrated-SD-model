"""
make_data_provenance.py

Writes docs/data_provenance.csv: one row per city-specific input or parameter of city_config.py (the values the
model actually runs with, read from the CityConfig objects after all module-level updates) and per input file.
Columns: city, sub_model, parameter, value, unit, type, source, note.

type is one of observed, domain-model output, calibrated, literature, assumed. The type and source annotations below are
taken from the code comments of city_config.py and the builder scripts; a parameter without an annotation gets
type = assumed and source = TODO. The note column also marks parameters that have no effect in the current
configuration (checked by tests/test_levers.py and docs/calibration.md).

Decision numbers "Dnn" (D32-D60) refer to the decision log of the regsim repository in which the joint
calibration was run; that log is not part of this repository. Deliverables: D1.3 (behaviour model, coping
types), D2.4 (SD model), D3.3 (Tallinn), D3.4a (Naples), D3.4b (Granollers), D3.5 (South Westphalia).

Usage: python scripts/make_data_provenance.py
"""

from __future__ import annotations

import csv
import dataclasses
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import city_config as cc  # noqa: E402
import logit_no_effect  # noqa: E402

OUT = ROOT / "docs" / "data_provenance.csv"
CITIES = {"Tallinn": cc.TALLINN, "Granollers": cc.GRANOLLERS, "Naples": cc.NAPLES, "South Westphalia": cc.SOUTH_WESTPHALIA}
SUBMODELS = {"mobility": "mobility", "energy_demand": "energy demand", "energy_supply": "energy supply",
             "transport_energy": "energy demand (transport)", "microclimate": "microclimate"}
TYPES = ("observed", "domain-model output", "calibrated", "literature", "assumed")

UNITS = {
    "population_internal": "persons", "population_od": "persons",
    "pop_net_increase_internal": "persons/yr", "pop_net_increase_od": "persons/yr",
    "initial_trip_length_internal": "km", "initial_trip_length_od": "km", "initial_trip_rate": "trips/person/day",
    "initial_travel_speed": "km/h", "trip_length_by_mode": "km", "travel_time_by_mode": "h",
    "mode_specific_trip_length": "km", "coping_type_distribution": "share",
    "cooling_degree_days": "K d", "cooling_degree_days_trajectory": "K d",
    "policy_car_costs_fuel": "EUR/km", "policy_car_costs_ev": "EUR/km", "policy_capacity_adaptation": "factor",
    "policy_parking_cost_adaptation": "factor", "policy_area_toll": "EUR/entry", "policy_road_pricing": "EUR/km",
    "policy_cycling_attractiveness": "utility units", "policy_pt_traveltime_adaptation": "factor",
    "policy_distance_adaptation": "share/yr x 10", "policy_car_passenger_attractiveness": "utility units",
    "policy_ev_adoption_adaptation": "factor", "policy_street_green": "0-1",
    "ev_pi_trajectory": "% of fleet", "ev_bau_trajectory": "% of fleet", "ev_bau_damping_pivot_year": "year",
    "value_of_time_base": "EUR/h", "value_of_time_dist": "EUR/h", "car_cost_per_km_fuel_constant": "EUR/km",
    "car_cost_per_km_ev_constant": "EUR/km", "parking_cost_base": "EUR/trip", "pt_cost_by_zone": "EUR/trip",
    "access_time_by_mode": "h", "road_pricing_od_km": "km", "road_pricing_km_scale": "factor",
    "logit_scale": "1/EUR", "logit_adjustment": "share/yr", "lever_calibration": "factor",
    "cycling_resistance_reduction": "share", "traffic_calming_time_bonus": "share", "fifteen_minute_time_bonus": "share",
    "attr_offset": "EUR", "base_attr_by_mode_and_zone": "EUR", "mode_change_damping": "factor",
    "network_capacity": "car trips/day",
    "bau_growth": "1/yr", "grid_emission_factor": "kg CO2/kWh", "fossil_power_emission_factor": "kg CO2/kWh",
    "fuel_ef_transport_t_per_gwh": "t CO2/GWh", "fuel_ef_other_t_per_gwh": "t CO2/GWh",
    "waste_fossil_ef_t_per_gwh": "t CO2/GWh", "dh_boiler_efficiency": "share", "plater_pv_target_2050": "MWp",
    "policy_supply": "share of the 2019-2050 change",
    "car_fossil_kwh_per_vkm": "kWh/vkm", "car_electric_kwh_per_vkm": "kWh/vkm", "load_factor": "persons/vehicle",
    "od_energy_share": "share", "non_fossil_fuel_share": "share", "city_area_km2": "km2", "output_scale": "factor", "change_weight": "factor",
}

# fields without effect in the current configuration (note added automatically)
NEVER_READ = {"spatial_structure": "metadata for the donor choice of the transfer (regsim); not read by the model",
              "detailed_heating_breakdown": "not read by the model",
              "has_district_heating": "not read by the model (district heat follows the supply table)",
              "plater_pv_target_2050": "not read by the model; PV capacity comes from the supply table",
              "policy_ev_adoption_adaptation": "interpolated but not used by the model"}
LOGIT_NOTE = "no effect with the logit mode choice: constant across years, cancels in the pivot-point logit (D51)"
CITY_ID = {"Tallinn": "tallinn", "Granollers": "granollers", "Naples": "naples", "South Westphalia": "south_westphalia"}
NO_EFFECT = ("no effect under logit", "no effect in this configuration")  # column `effect` (scripts/logit_no_effect.py)

ABM = "ABM light base-year export"
_TALLINN_POLICY = ("domain-model output", "D3.3 Table 1 (ABM light optimised scenario)", "measure intensity of the domain-model scenario")
_NAPLES_POLICY = ("domain-model output", "D3.4a Table A-27 (ABM light optimised scenario)", "measure intensity of the domain-model scenario")
_SWF_POLICY = ("domain-model output", "D3.5 Table 23 (ABM light optimised scenario)", "measure intensity of the domain-model scenario")
_V8 = "granollers_integrated_model.py (standalone v8)"
_HEATCO = ("assumed", "HEATCO D5 Tables 0.3/0.4 (car, short trips), updated to 2019 with GDP elasticity 0.7 and HICP (D52, D55)",
           "literature value transfer")
_TIME_BONUS = {city: ("domain-model output", f"{table}, rows Traffic Calming and 15-Minute City (walk and cycling bonus, "
                      "perceived travel time); D41", "perceived-time bonus")
               for city, table in (("Tallinn", "D3.3 Table 1"), ("Naples", "D3.4a Table A-27"),
                                   ("South Westphalia", "D3.5 Table 23"))}
_JOINT = "joint fit to the ABM light pathway pkm shares and single-measure effects (regsim sd_knowing.recalibrate_joint, D38)"
_ADJ = ("bound 0.5 inside the short-run / long-run ratios of the transport-demand literature (docs/calibration.md, "
        "section Adjustment rate); author decision of 11 December 2026 (docs/smoothing.md), time constant 1.44 years")

ANNOT: dict[tuple[str, str], tuple[str, str, str]] = {
    # ---------------- Tallinn ----------------
    ("Tallinn", "population_internal"): ("observed", "ABM light demand input (abm_base_year/abm_light_population.csv)", "core zones, base year (D52)"),
    ("Tallinn", "population_od"): ("observed", "ABM light demand input (abm_base_year/abm_light_population.csv)", "surrounding zones, base year (D52)"),
    ("Tallinn", "pop_net_increase_internal"): ("domain-model output", "ABM light population scenarios 2030/2040/2050 (abm_light_population.csv)", ""),
    ("Tallinn", "pop_net_increase_od"): ("domain-model output", "ABM light population scenarios 2030/2040/2050 (abm_light_population.csv)", ""),
    ("Tallinn", "initial_trip_length_internal"): ("domain-model output", f"{ABM} (abm_base_year/tallinn.json, abm_base_year.py; D47)", "class centroids"),
    ("Tallinn", "initial_trip_length_od"): ("domain-model output", f"{ABM} (abm_base_year/tallinn.json; D47)", "class centroids"),
    ("Tallinn", "initial_trip_rate"): ("domain-model output", f"{ABM} (abm_base_year/tallinn.json; D47)", "trips / zone population"),
    ("Tallinn", "initial_travel_speed"): ("domain-model output", f"{ABM} (abm_base_year/tallinn.json; D47)", "length / door-to-door time"),
    ("Tallinn", "trip_length_by_mode"): ("domain-model output", f"{ABM} (abm_base_year/tallinn.json; D47)", ""),
    ("Tallinn", "travel_time_by_mode"): ("domain-model output", f"{ABM} (abm_base_year/tallinn.json; D47)", "door-to-door"),
    ("Tallinn", "coping_type_distribution"): ("observed", "D3.3 Table 28 / Fig. 73 (KNOWING survey 2023, metropolitan Estonia)", ""),
    ("Tallinn", "value_of_time_base"): ("calibrated", "joint fit on the ABM light base year (D48)", "3 x the class-B value of D39"),
    ("Tallinn", "value_of_time_profile_scale"): ("assumed", "D48", "+/-5 % spread across coping types"),
    ("Tallinn", "cooling_degree_days"): ("domain-model output", "MAED-City base year, D3.3 Table 7", ""),
    ("Tallinn", "cooling_degree_days_trajectory"): ("domain-model output", "MAED-City CETS, D3.3 Table 7", ""),
    ("Tallinn", "policy_car_costs_fuel"): ("assumed", "mob_inp10.xlsx (Vensim mobility inputs)", ""),
    ("Tallinn", "policy_car_costs_ev"): ("assumed", "mob_inp10.xlsx (Vensim mobility inputs)", ""),
    ("Tallinn", "policy_capacity_adaptation"): _TALLINN_POLICY,
    ("Tallinn", "policy_parking_cost_adaptation"): _TALLINN_POLICY,
    ("Tallinn", "policy_area_toll"): _TALLINN_POLICY,
    ("Tallinn", "policy_road_pricing"): _TALLINN_POLICY,
    ("Tallinn", "policy_pt_traveltime_adaptation"): _TALLINN_POLICY,
    ("Tallinn", "policy_distance_adaptation"): ("assumed", "mob_inp10.xlsx (Vensim mobility inputs)", "15-minute city"),
    ("Tallinn", "policy_car_passenger_attractiveness"): _TALLINN_POLICY,
    ("Tallinn", "policy_cycling_attractiveness"): ("assumed", "mob_inp10.xlsx (Vensim mobility inputs)", ""),
    ("Tallinn", "policy_ev_adoption_adaptation"): ("assumed", "mob_inp10.xlsx (Vensim mobility inputs)", ""),
    ("Tallinn", "ev_pi_trajectory"): ("domain-model output", "D3.3 Table 1 (ZEV share 18/45/80 %, D42); 2019-2024: Estonian fleet (elektriauto.ee, EAFO)", ""),
    ("Tallinn", "ev_bau_trajectory"): ("domain-model output", "MAED-City BAU, D3.3 Table 5 (D59)", ""),
    ("Tallinn", "initial_split_by_coping_type"): ("assumed", "D45 with the car odds ratio of coping type A from D1.3 (62 % against 45.7 %)", "model option"),
    ("Tallinn", "push_levers_by_compliance"): ("assumed", "D48 with the parking compliance per coping type of D3.3 Table 30", "model option"),
    ("Tallinn", "road_pricing_od_km"): ("domain-model output", "mean internal car trip of ABM light (D49)", ""),
    ("Tallinn", "road_pricing_km_scale"): ("domain-model output", "ABM light in-area car vkm per trip, 2040 (abm_light_pricing_proxies.csv, D53)", "8.292 / 7.96"),
    ("Tallinn", "shorter_trips_rechoose_mode"): ("assumed", "D49", "model option"),
    ("Tallinn", "mode_choice"): ("assumed", "D51", "model option: pivot-point logit"),
    ("Tallinn", "logit_scale"): ("calibrated", _JOINT, ""),
    ("Tallinn", "logit_adjustment"): ("literature", _ADJ, "the joint fit gave 0.6973; one-at-a-time, other parameters unchanged"),
    ("Tallinn", "lever_calibration"): ("calibrated", _JOINT, "TR Cal per intervention"),
    ("Tallinn", "cycling_resistance_reduction"): ("domain-model output", "D3.3 Table 1 (cycling: core network -25/-75/-90 %, citywide -5/-15/-25 %, mean; D41)", ""),
    ("Tallinn", "traffic_calming_time_bonus"): _TIME_BONUS["Tallinn"],
    ("Tallinn", "fifteen_minute_time_bonus"): _TIME_BONUS["Tallinn"],
    ("Tallinn", "xlsx_path"): ("domain-model output", "MAED-City CETS table (Tallinn), D3.3", ""),
    ("Tallinn", "bau_growth"): ("domain-model output", "MAED-City BAU results, D3.3 section 5.3.3.2 (D58)", "annual growth per sector group"),
    ("Tallinn", "bau_row_ratio"): ("domain-model output", "household cooling, MAED-City BAU against CETS 2050: AC share x specific cooling requirement, D3.3 Table 5", "ratio rises linearly from 1 in 2019 [A]"),
    ("Tallinn", "dh_boiler_efficiency"): ("assumed", "city_config.py [A]", "district heat boilers by fuel input"),
    ("Tallinn", "dh_chp_boiler_import_heat"): ("assumed", "CHANGELOG 14 December 2026", "model option: Peat CHP heat of the supply table fills the district-heat gap"),
    ("Tallinn", "waste_fossil_ef_t_per_gwh"): ("calibrated", "MAED-City direct CO2 2019 = 901 kt, D3.3", "fossil part of the Iru waste CHP"),
    ("Tallinn", "policy_supply"): ("assumed", "IESopt district-heat state reached by 2040, implied by the CO2 KPIs of D3.3 Table 6", "[A]"),
    ("Tallinn", "grid_emission_factor"): ("assumed", "2019: Elering / Competition Authority; 2024: Ember, Nowtricity; 2030, 2050: Estonia NECP 2025 (desk research)",
                                          "replaces the .mdl assumption 0.4 -> 0; official projection to be confirmed"),
    ("Tallinn", "fuel_ef_transport_t_per_gwh"): ("observed", "IPCC 2006 defaults weighted with the fuels of D3.3 Table 3", ""),
    ("Tallinn", "fuel_ef_other_t_per_gwh"): ("observed", "IPCC 2006 defaults weighted with the fuels of D3.3 Table 3", ""),
    ("Tallinn", "car_fossil_kwh_per_vkm"): ("assumed", "ODYSSEE-MURE 2023 (new cars > 6 l/100 km) x 1.3 fleet factor, 9.6 kWh/l", ""),
    ("Tallinn", "car_electric_kwh_per_vkm"): ("assumed", "emobpy cold-climate EV consumption (22.2 kWh/100 km)", ""),
    ("Tallinn", "load_factor"): ("domain-model output", "MAED-City key measures, D3.3", ""),
    ("Tallinn", "od_energy_share"): ("assumed", "GPC induced-activity method", "half of the trips crossing the boundary"),
    ("Tallinn", "calibration_csv"): ("domain-model output", "PALM-4U land-cover class table (mc4_cal_tallinn.csv), D3.3 / D2.4", ""),
    ("Tallinn", "city_area_km2"): ("observed", "D3.3 p. 1 gives 159.37 km2 (printed as m2)", "the configuration uses 159.2 km2, 0.1 % less; origin of 159.2 not documented"),
    ("Tallinn", "coupling"): ("assumed", "D2.4 Table 14 (pathway coupling of greening with traffic calming, D60)", "model option"),
    ("Tallinn", "xlsx_path:supply"): ("domain-model output", "Supply_Data_Tallinn.xlsx from the IESopt results Tallinn of 13 November 2025, sheet Yearly balance (Zenodo 10.5281/zenodo.17608699)", "all 52 values equal (docs/port_verification.md)"),
    ("Tallinn", "output_scale"): ("calibrated", "PALM-4U scenario rasters (Zenodo 10.5281/zenodo.25017130, corrected Tmax 2040), means within the city boundary (GISCO LAU 2021) 2030/2040/2050", "least squares over the three years"),
    ("Tallinn", "fit_method"): ("assumed", "D2.4 section 4.2.4 and Submodel_MicroClimate_v4.mdl (pooled structure), with the within-class changes (paper Task F)", "joint: signs of D2.4 Figure 28 and D3.3 5.5.7"),
    ("Tallinn", "change_weight"): ("assumed", "paper Task F (scripts/microclimate_fit_tallinn.py)", "levels and changes weighted equally"),
    ("Tallinn", "development_in_reference"): ("assumed", "city_config.py [A]", "new buildings of the PALM-4U scenarios belong to BAU"),
    # ---------------- Granollers ----------------
    ("Granollers", "population_internal"): ("observed", "EN_MEADCityInput_0527_v6.xlsx row 35 (ICAEN/Ajuntament 2019)", ""),
    ("Granollers", "population_od"): ("assumed", _V8, "hard-coded in the v8 script"),
    ("Granollers", "initial_trip_length_internal"): ("observed", f"PMUS 2009 travel survey, as transcribed in {_V8}", "primary table to be confirmed"),
    ("Granollers", "initial_trip_length_od"): ("observed", f"PMUS 2009 travel survey, as transcribed in {_V8}", "primary table to be confirmed"),
    ("Granollers", "initial_trip_rate"): ("observed", f"PMUS 2009 travel survey, as transcribed in {_V8}", "primary table to be confirmed"),
    ("Granollers", "initial_travel_speed"): ("assumed", _V8, "value of the v8 model; primary source not documented by its authors (docs/limitations.md)"),
    ("Granollers", "mode_specific_trip_length"): ("observed", f"PMUS 2009 travel survey, as transcribed in {_V8}", "v8 pkm fix; primary table to be confirmed"),
    ("Granollers", "trip_length_by_mode"): ("assumed", "derived in city_config._granollers_tables (D55)", "class centroids scaled to the mode-specific mean length"),
    ("Granollers", "travel_time_by_mode"): ("assumed", "derived in city_config._granollers_tables (D55)", "length / speed + access time"),
    ("Granollers", "coping_type_distribution"): ("observed", "D3.4b section 5.3.3 (KNOWING survey 2023, urban Spain)", ""),
    ("Granollers", "cooling_degree_days"): ("observed", "PVGIS / Catalan climate data", ""),
    ("Granollers", "policy_capacity_adaptation"): ("assumed", f"{_V8} (CAS)", ""),
    ("Granollers", "policy_parking_cost_adaptation"): ("assumed", f"{_V8} (PAS)", ""),
    ("Granollers", "policy_road_pricing"): ("assumed", "KNOWING pathway figure: introduced after 2030, 0.30 EUR/km by 2040", ""),
    ("Granollers", "policy_cycling_attractiveness"): ("assumed", "KNOWING pathway figure: 66 % of the SUMP cycling measures by 2030, 100 % by 2040", ""),
    ("Granollers", "policy_pt_traveltime_adaptation"): ("assumed", f"{_V8} (PTS)", ""),
    ("Granollers", "policy_car_passenger_attractiveness"): ("assumed", f"{_V8} (CPS)", ""),
    ("Granollers", "policy_street_green"): ("assumed", f"{_V8} (ramp RP)", ""),
    ("Granollers", "area_toll_applicable"): ("assumed", _V8, "city too small for a cordon"),
    ("Granollers", "ev_pi_trajectory"): ("assumed", f"{_V8} (EV_PI); KNOWING pathway figure (20 / 55 / 80 %)", ""),
    ("Granollers", "ev_bau_trajectory"): ("assumed", "fleet share of 2019 kept (no MAED-City BAU for Granollers)", ""),
    ("Granollers", "bau_growth"): ("assumed", "2019 energy intensity per inhabitant; population 60,108 -> 76,500 by 2050 (EN_MEADCityInput_0527_v6.xlsx row 35)", "every group grows with the population"),
    ("Granollers", "value_of_time_base"): _HEATCO,
    ("Granollers", "value_of_time_dist"): ("assumed", _V8, ""),
    ("Granollers", "access_time_by_mode"): ("assumed", f"{_V8} (TR_AccessTime)", "value of the v8 model; primary source not documented by its authors (docs/limitations.md)"),
    ("Granollers", "pt_cost_by_zone"): ("assumed", f"{_V8} (TR_Cost_PT)", "value of the v8 model; primary source not documented by its authors (docs/limitations.md)"),
    ("Granollers", "car_cost_per_km_fuel_constant"): ("assumed", _V8, "value of the v8 model; primary source not documented by its authors (docs/limitations.md)"),
    ("Granollers", "car_cost_per_km_ev_constant"): ("assumed", _V8, "value of the v8 model; primary source not documented by its authors (docs/limitations.md)"),
    ("Granollers", "parking_cost_base"): ("assumed", _V8, "value of the v8 model; primary source not documented by its authors (docs/limitations.md)"),
    ("Granollers", "initial_split_by_coping_type"): ("assumed", "D45, D55", "model option"),
    ("Granollers", "push_levers_by_compliance"): ("assumed", "D48, D55", "model option"),
    ("Granollers", "road_pricing_od_km"): ("assumed", "mean internal car trip (mode_specific_trip_length)", ""),
    ("Granollers", "shorter_trips_rechoose_mode"): ("assumed", "D49, D55", "model option"),
    ("Granollers", "street_green_by_pi"): ("assumed", "D55", "model option"),
    ("Granollers", "mode_choice"): ("assumed", "D51, D55", "model option: pivot-point logit"),
    ("Granollers", "logit_scale"): ("calibrated", "transferred: similarity-weighted mean of the donors Tallinn (0.73), Naples (0.27) and South Westphalia (0), D56", "not fitted to Granollers data"),
    ("Granollers", "logit_adjustment"): ("calibrated", "transferred: similarity-weighted mean of the donors Tallinn (0.73), Naples (0.27) and South Westphalia (0), D56", "not fitted to Granollers data"),
    ("Granollers", "lever_calibration"): ("calibrated", "transferred: fitted to the single-measure effects implied by the donors' semi-elasticities at the intensities of the KNOWING pathway figure (D55, D56; knowing-city-dashboards cities/granollers/scripts/transfer.py)",
                                         "street_green = 0 switches street greening off"),
    ("Granollers", "cycling_resistance_reduction"): ("domain-model output", "mean of the cycling measures of the three ABM light cities (D41, D55)", "transferred"),
    ("Granollers", "traffic_calming_time_bonus"): ("domain-model output", "ABM light measure tables (D41, D55)", "transferred"),
    ("Granollers", "xlsx_path"): ("assumed", "EN_MEADCityInput_0527_v6.xlsx: 2019 ICAEN/Ajuntament, IDAE SPAHOUSEC III; trajectory PAESC -40 % by 2030 and net zero 2050",
                                  "per-row references in columns J/K of the workbook; no MAED-City run for Granollers"),
    ("Granollers", "grid_emission_factor"): ("assumed", "2019: REE (observed); 2030: PNIEC; 2050: near-zero residual", ""),
    ("Granollers", "plater_pv_target_2050"): ("assumed", "PLATER (Catalonia territorial renewable energy plan)", ""),
    ("Granollers", "synthetic_supply_data"): ("assumed", f"{_V8}: PV 2 -> 79.9 MWp (PLATER) at 1.5 GWh/MWp; gas CHP 15 -> 2 MW at 2 GWh/MW", ""),
    ("Granollers", "fossil_power_dispatch_mode"): ("assumed", _V8, "gas CHP runs at its capacity-determined output"),
    ("Granollers", "fossil_power_decay_per_year"): ("assumed", _V8, ""),
    ("Granollers", "fossil_power_emission_factor"): ("assumed", _V8, "gas CHP"),
    ("Granollers", "has_district_heating"): ("observed", _V8, "no district heating network"),
    # ---------------- Naples ----------------
    ("Naples", "population_internal"): ("observed", "ABM light demand input (abm_base_year/abm_light_population.csv)", "core zones, base year (D52); replaces 954,318 of D3.4a Table A-15"),
    ("Naples", "population_od"): ("observed", "ABM light demand input (abm_base_year/abm_light_population.csv)", "surrounding zones, base year (D52)"),
    ("Naples", "pop_net_increase_internal"): ("domain-model output", "ABM light population scenarios (abm_light_population.csv)", ""),
    ("Naples", "pop_net_increase_od"): ("domain-model output", "ABM light population scenarios (abm_light_population.csv)", ""),
    ("Naples", "initial_trip_length_internal"): ("domain-model output", f"{ABM} (abm_base_year/naples.json; D52)", "class centroids"),
    ("Naples", "initial_trip_length_od"): ("domain-model output", f"{ABM} (abm_base_year/naples.json; D52)", "class centroids"),
    ("Naples", "initial_trip_rate"): ("domain-model output", f"{ABM} (abm_base_year/naples.json; D52)", ""),
    ("Naples", "initial_travel_speed"): ("domain-model output", f"{ABM} (abm_base_year/naples.json; D52)", ""),
    ("Naples", "trip_length_by_mode"): ("domain-model output", f"{ABM} (abm_base_year/naples.json; D52)", ""),
    ("Naples", "travel_time_by_mode"): ("domain-model output", f"{ABM} (abm_base_year/naples.json; D52)", ""),
    ("Naples", "mode_specific_trip_length"): ("assumed", "estimate (city_config.py)", "used by the mode_specific pkm method; to be replaced by survey values"),
    ("Naples", "coping_type_distribution"): ("observed", "D3.4a Fig. A-94 (KNOWING survey 2023, metropolitan Italy)", ""),
    ("Naples", "cooling_degree_days"): ("domain-model output", "MAED-City base year, D3.4a heat-wave table", ""),
    ("Naples", "cooling_degree_days_trajectory"): ("domain-model output", "MAED-City CETS 2050, D3.4a", ""),
    ("Naples", "value_of_time_base"): _HEATCO,
    ("Naples", "value_of_time_dist"): ("assumed", "as Granollers v8", ""),
    ("Naples", "pt_cost_by_zone"): ("observed", "ANM/EAV flat fare 2019 (OD zone)", ""),
    ("Naples", "car_cost_per_km_fuel_constant"): ("observed", "ACI 2019 (Italian average fuel cost per km)", ""),
    ("Naples", "car_cost_per_km_ev_constant"): ('assumed', 'assumption of the port: energy cost per km of a battery-electric car; D3.4a and D3.5 give no energy cost per km (only total running costs after Kraus et al. 2021, D3.4a Figure A-85, D3.5 Figure 45)', 'docs/limitations.md'),
    ("Naples", "parking_cost_base"): ("assumed", "estimate (0.5-2 EUR/h urban parking)", ""),
    ("Naples", "access_time_by_mode"): ("assumed", "estimate (city_config.py)", ""),
    ("Naples", "policy_capacity_adaptation"): _NAPLES_POLICY,
    ("Naples", "policy_parking_cost_adaptation"): _NAPLES_POLICY,
    ("Naples", "policy_area_toll"): _NAPLES_POLICY,
    ("Naples", "policy_road_pricing"): _NAPLES_POLICY,
    ("Naples", "policy_pt_traveltime_adaptation"): ("domain-model output", "D3.4a Table A-27 (2040, 2050); 2030 value 0.90 assumed (metro extensions not quantified)", ""),
    ("Naples", "policy_distance_adaptation"): ("assumed", "as Tallinn (15-minute city)", ""),
    ("Naples", "policy_car_passenger_attractiveness"): ("domain-model output", "D3.4a Table A-27 (car occupancy -5/-15/-25 %)", ""),
    ("Naples", "policy_cycling_attractiveness"): ("assumed", "Naples PUMS 2021 (12 new routes)", ""),
    ("Naples", "area_toll_applicable"): ("observed", "Naples ZTL in place", ""),
    ("Naples", "ev_pi_trajectory"): ("domain-model output", "D3.4a Table A-27 (ZEV 18/51/85 %); 2019-2025: EAFO, PNIEC 2023", ""),
    ("Naples", "ev_bau_trajectory"): ("domain-model output", "MAED-City BAU, D3.4a Table A-15 (D59)", ""),
    ("Naples", "ev_bau_damping_pivot_year"): ("assumed", "as Tallinn", "superseded by ev_bau_trajectory"),
    ("Naples", "initial_split_by_coping_type"): ("assumed", "D45", "model option"),
    ("Naples", "push_levers_by_compliance"): ("assumed", "D48", "model option"),
    ("Naples", "road_pricing_od_km"): ("domain-model output", "ABM light (D52)", "in-city part of OD car trips"),
    ("Naples", "road_pricing_km_scale"): ("domain-model output", "ABM light in-area car vkm per trip (abm_light_pricing_proxies.csv, D53)", "6.987 / 8.26"),
    ("Naples", "shorter_trips_rechoose_mode"): ("assumed", "D49", "model option"),
    ("Naples", "mode_choice"): ("assumed", "D51, D52", "model option: pivot-point logit"),
    ("Naples", "logit_scale"): ("calibrated", _JOINT + " on the ABM light export (D52), adjustment rate at most 0.5", "scale and lever factors act only as products"),
    ("Naples", "logit_adjustment"): ("literature", _ADJ, "the joint refit ends at this bound (scripts/refit_smoothing.py, variant c2)"),
    ("Naples", "lever_calibration"): ("calibrated", _JOINT + " (D52), adjustment rate at most 0.5", "identifiability profile in docs/calibration.md"),
    ("Naples", "cycling_resistance_reduction"): ("domain-model output", "D3.4a Table A-27 (citywide -5/-15/-25 %; D41)", ""),
    ("Naples", "traffic_calming_time_bonus"): _TIME_BONUS["Naples"],
    ("Naples", "fifteen_minute_time_bonus"): _TIME_BONUS["Naples"],
    ("Naples", "xlsx_path"): ("domain-model output", "MAED-City results of D3.4a (Tables A-13, A-15, A-16, A-20 to A-22, Fig. A-62), reconstructed by build_naples_d34a_xlsx.py",
                              "reconstruction; a draft MAED-City CETS export was used only as a check"),
    ("Naples", "bau_growth"): ("domain-model output", "MAED-City BAU results, D3.4a (D58)", ""),
    ("Naples", "bau_row_ratio"): ("domain-model output", "household cooling, MAED-City BAU against CETS 2050: AC share x specific cooling requirement, D3.4a Table A-15", "ratio rises linearly from 1 in 2019 [A]"),
    ("Naples", "electrolysis_follows_h2_demand"): ("assumed", "model option: electrolyser electricity = IESopt path x hydrogen demand of the run / CETS hydrogen demand", ""),
    ("Naples", "grid_emission_factor"): ("assumed", "2019: Terna / Nowtricity (observed); 2030: PNIEC 2023; 2050: full decarbonisation", ""),
    ("Naples", "plater_pv_target_2050"): ("domain-model output", "D3.4a Table A-24", ""),
    ("Naples", "fossil_power_dispatch_mode"): ("assumed", "as Granollers", ""),
    ("Naples", "fossil_power_decay_per_year"): ("assumed", "as Granollers", ""),
    ("Naples", "fossil_power_emission_factor"): ("assumed", "as Granollers (gas CHP)", ""),
    ("Naples", "fuel_ef_transport_t_per_gwh"): ("observed", "IPCC 2006 defaults weighted with the fuels of D3.4a Table A-13", ""),
    ("Naples", "fuel_ef_other_t_per_gwh"): ("observed", "IPCC 2006 defaults weighted with the fuels of D3.4a Table A-13", ""),
    ("Naples", "car_fossil_kwh_per_vkm"): ("assumed", "estimate (Italian fleet about 7 l/100 km)", ""),
    ("Naples", "car_electric_kwh_per_vkm"): ("assumed", "estimate", ""),
    ("Naples", "load_factor"): ("domain-model output", "D3.4a Table A-15", ""),
    ("Naples", "od_energy_share"): ("assumed", "GPC induced-activity method", ""),
    ("Naples", "non_fossil_fuel_share"): ("domain-model output", "D3.4a Table A-13 (2019), Fig. A-60 (2030-2050)", ""),
    ("Naples", "detailed_heating_breakdown"): ("assumed", "build_naples_d34a_xlsx.py", ""),
    # ---------------- South Westphalia ----------------
    ("South Westphalia", "population_internal"): ("observed", "ABM light demand input (abm_base_year/abm_light_population.csv)", "base year (D52); D3.5 Table 11: 1,381,751"),
    ("South Westphalia", "population_od"): ("observed", "ABM light demand input (abm_base_year/abm_light_population.csv)", "base year (D52)"),
    ("South Westphalia", "pop_net_increase_internal"): ("domain-model output", "ABM light population scenarios (abm_light_population.csv)", ""),
    ("South Westphalia", "pop_net_increase_od"): ("domain-model output", "ABM light population scenarios (abm_light_population.csv)", ""),
    ("South Westphalia", "initial_trip_length_internal"): ("domain-model output", f"{ABM} (abm_base_year/swf.json; D52)", "class centroids"),
    ("South Westphalia", "initial_trip_length_od"): ("domain-model output", f"{ABM} (abm_base_year/swf.json; D52)", "class centroids"),
    ("South Westphalia", "initial_trip_rate"): ("domain-model output", f"{ABM} (abm_base_year/swf.json; D52)", ""),
    ("South Westphalia", "initial_travel_speed"): ("domain-model output", f"{ABM} (abm_base_year/swf.json; D52)", ""),
    ("South Westphalia", "trip_length_by_mode"): ("domain-model output", f"{ABM} (abm_base_year/swf.json; D52)", ""),
    ("South Westphalia", "travel_time_by_mode"): ("domain-model output", f"{ABM} (abm_base_year/swf.json; D52)", ""),
    ("South Westphalia", "coping_type_distribution"): ("observed", "D3.5 Fig. 56 (KNOWING survey 2023, rural Germany)", ""),
    ("South Westphalia", "cooling_degree_days"): ("domain-model output", "MAED-City base year, D3.5 Table 13", ""),
    ("South Westphalia", "cooling_degree_days_trajectory"): ("domain-model output", "MAED-City CETS 2050, D3.5 Table 13", ""),
    ("South Westphalia", "value_of_time_base"): _HEATCO,
    ("South Westphalia", "value_of_time_dist"): ("assumed", "as Granollers v8", ""),
    ("South Westphalia", "dh_chp_boiler_import_heat"): ("assumed", "CHANGELOG 14 December 2026", "model option: Natural Gas CHP and Peat CHP heat of the supply table fill the district-heat gap"),
    ("South Westphalia", "pt_cost_by_zone"): ("assumed", "placeholder of the port; D3.5 gives no fares", "placeholder"),
    ("South Westphalia", "car_cost_per_km_fuel_constant"): ("assumed", "7 l/100 km x 1.40 EUR/l (2019)", ""),
    ("South Westphalia", "car_cost_per_km_ev_constant"): ('assumed', 'assumption of the port: energy cost per km of a battery-electric car; D3.4a and D3.5 give no energy cost per km (only total running costs after Kraus et al. 2021, D3.4a Figure A-85, D3.5 Figure 45)', 'docs/limitations.md'),
    ("South Westphalia", "parking_cost_base"): ("domain-model output", "D3.5 Table 23 (0.5-2.5 EUR/h)", ""),
    ("South Westphalia", "policy_capacity_adaptation"): _SWF_POLICY,
    ("South Westphalia", "policy_parking_cost_adaptation"): _SWF_POLICY,
    ("South Westphalia", "policy_road_pricing"): _SWF_POLICY,
    ("South Westphalia", "policy_pt_traveltime_adaptation"): _SWF_POLICY,
    ("South Westphalia", "policy_distance_adaptation"): _SWF_POLICY,
    ("South Westphalia", "policy_car_passenger_attractiveness"): _SWF_POLICY,
    ("South Westphalia", "policy_cycling_attractiveness"): _SWF_POLICY,
    ("South Westphalia", "area_toll_applicable"): ("domain-model output", "D3.5 Table 23 (no area toll)", ""),
    ("South Westphalia", "ev_pi_trajectory"): ("domain-model output", "D3.5 Table 11 (2019: 0.2 %), Table 23 (19/64/91 %)", ""),
    ("South Westphalia", "ev_bau_trajectory"): ("domain-model output", "MAED-City BAU, D3.5 Table 11 (D59)", ""),
    ("South Westphalia", "xlsx_path:supply"): ("domain-model output", "Supply_Data_SouthWestphalia.xlsx from the IESopt results SWF of 13 November 2025, sheet Yearly balance (Zenodo 10.5281/zenodo.17608699), as D3.5 Tables 15-22", "59 of 60 values equal (docs/port_verification.md)"),
    ("Naples", "xlsx_path:supply"): ("domain-model output", "IESopt results Naples of 13 November 2025, sheet Yearly balance (Zenodo 10.5281/zenodo.17608699), via D3.4a Tables A-19, A-24, A-25, A-26", "27 of 29 values equal (docs/port_verification.md)"),
    ("South Westphalia", "reference_utility_trend"): ("calibrated", "fit to the ABM light reference pkm shares 2030/2040/2050 at PI = 0 (abm_base_year/abm_light_swf.csv)", "RMS 0.3 pp"),
    ("South Westphalia", "ev_bau_damping_pivot_year"): ("assumed", "as Tallinn", "superseded by ev_bau_trajectory"),
    ("South Westphalia", "initial_split_by_coping_type"): ("assumed", "D45", "model option"),
    ("South Westphalia", "push_levers_by_compliance"): ("assumed", "D48", "model option"),
    ("South Westphalia", "road_pricing_od_km"): ("domain-model output", "ABM light (D52)", "in-city part of OD car trips"),
    ("South Westphalia", "road_pricing_km_scale"): ("domain-model output", "ABM light in-area car vkm per trip (abm_light_pricing_proxies.csv, D53)", "8.909 / 8.37"),
    ("South Westphalia", "shorter_trips_rechoose_mode"): ("assumed", "D49", "model option"),
    ("South Westphalia", "spatial_structure"): ("assumed", "D56", "polycentric rural"),
    ("South Westphalia", "mode_choice"): ("assumed", "D51, D52", "model option: pivot-point logit"),
    ("South Westphalia", "logit_scale"): ("calibrated", _JOINT + " on the ABM light export (D52)", "close to its lower bound"),
    ("South Westphalia", "logit_adjustment"): ("literature", _ADJ, "the joint fit gave 1 (upper bound); one-at-a-time, other parameters unchanged"),
    ("South Westphalia", "lever_calibration"): ("calibrated", _JOINT + " (D52)", "parking, cycling and car passenger at their bounds; road pricing refitted alone (10.5, December 2026)"),
    ("South Westphalia", "cycling_resistance_reduction"): ("domain-model output", "D3.5 Table 23 (network -25/-75/-90 %, local -5/-15/-25 %, mean; D41)", ""),
    ("South Westphalia", "traffic_calming_time_bonus"): _TIME_BONUS["South Westphalia"],
    ("South Westphalia", "fifteen_minute_time_bonus"): _TIME_BONUS["South Westphalia"],
    ("South Westphalia", "xlsx_path"): ("domain-model output", "MAED-City results of D3.5 (Tables 9, 11, 12, 13, 16-18, Fig. 22), reconstructed by build_southwestphalia_xlsx.py",
                                        "reconstruction; to be replaced by the MAED-City CETS export"),
    ("South Westphalia", "bau_growth"): ("domain-model output", "MAED-City BAU results, D3.5 section 5.3.3.2 (D58)", ""),
    ("South Westphalia", "bau_row_ratio"): ("domain-model output", "household cooling, MAED-City BAU against CETS 2050: AC share x specific cooling requirement, D3.5 Table 11", "ratio rises linearly from 1 in 2019 [A]"),
    ("South Westphalia", "electrolysis_follows_h2_demand"): ("assumed", "model option: electrolyser electricity = IESopt path x hydrogen demand of the run / CETS hydrogen demand", ""),
    ("South Westphalia", "vkm_from_driver_km"): ("assumed", "model option: vehicle-km = car-driver km, occupancy from the mode choice as in ABM light", ""),
    ("South Westphalia", "car_fossil_efficiency_index"): ("calibrated", "fitted to the MAED-City BAU passenger transport final energy 2050 (D3.5 section 5.3.3.2: 12.6 TWh)", "specific consumption of fossil cars, linear from 2019"),
    ("South Westphalia", "grid_emission_factor"): ("assumed", "2019: UBA (observed); 2030, 2050 assumed (80 % RE by 2030, climate neutrality 2045)", "not from D3.5"),
    ("South Westphalia", "plater_pv_target_2050"): ("domain-model output", "IESopt, D3.5", ""),
    ("South Westphalia", "fuel_ef_transport_t_per_gwh"): ("observed", "IPCC 2006 defaults weighted with the fuels of D3.5 Table 9", ""),
    ("South Westphalia", "fuel_ef_other_t_per_gwh"): ("observed", "IPCC 2006 defaults weighted with the fuels of D3.5 Table 9", ""),
    ("South Westphalia", "car_fossil_kwh_per_vkm"): ("assumed", "estimate (German fleet about 7.4 l/100 km)", ""),
    ("South Westphalia", "car_electric_kwh_per_vkm"): ("assumed", "estimate", ""),
    ("South Westphalia", "load_factor"): ("domain-model output", "D3.5 Table 11", ""),
    ("South Westphalia", "od_energy_share"): ("assumed", "GPC induced-activity method", ""),
    ("South Westphalia", "non_fossil_fuel_share"): ("domain-model output", "D3.5 Table 9 (2019), Fig. 22 and Table 18 (2030-2050)", ""),
}

# parameters annotated alike for every city (used when no city-specific annotation exists)
_CLASS_R = ("calibrated", "class-R fit of the pairwise-flow mode change (regsim sd_knowing.recalibrate_class_r / recalibrate_joint, D32-D38)",
            "earlier calibration stage")
ANNOT_ALL = {
    "mode_change_damping": _CLASS_R,
    "attr_offset": _CLASS_R,
    "mode_change_destination_weighting": ("assumed", "D43", "model option"),
    "mode_change_destination_blend": ("assumed", "D43", "Tallinn: bicycle share close to 0 in the base year"),
    "attr_distinction": ("assumed", "D46 (Tallinn), granollers_integrated_model.py v8 (others)", ""),
    "base_attr_by_mode_and_zone": ("assumed", "granollers_integrated_model.py v8 (TR_BaseAttr); start values for the other cities", ""),
    "apply_cdd_baseattr_compensation": ("assumed", "mobility._compute_baseattr_calibration", "model option"),
    "ev_bau_damping_pivot_year": ("assumed", "mobility.py (BAU at half the PI = 1 gain from the pivot year)", ""),
}

# structural defaults that act in every city (one row each, city = all)
SHARED = [
    ("mobility", "parking_compliance_by_type", "share", "observed", "D3.3 Table 30 (compliance with parking removal per coping type, D1.3 behaviour model)", ""),
    ("mobility", "ev_ban_compliance_by_type", "share", "observed", "D3.3 Table 30 (compliance with a ban on combustion-car sales per coping type)", ""),
    ("mobility", "coping_car_odds_ratio_type_a", "ratio", "observed", "D1.3 (car use of type A 62 % against 45.7 % mean of six countries)", "used with initial_split_by_coping_type"),
    ("mobility", "heat_active_per_cdd", "1/(K d)", "assumed", "Boecker et al. 2019; Hogeweij et al. 2026; Belloc et al. 2025; Renninger et al. 2026 (mobility._heat_transfer)", "0.02 per hot-day degree day / 365"),
    ("mobility", "heat_pt_per_cdd", "1/(K d)", "assumed", "half of the active-mode effect (mobility._heat_transfer)", ""),
    ("energy supply", "dispatch, emission structure", "-", "assumed", "Submodel_EnergySupply_v4.mdl; Granollers v8 ParentModel_Energy_corrected.mdl", ""),
]

FILES = [
    ("Tallinn", "energy demand", "EN_MEADCityInput.xlsx", "domain-model output", "MAED-City CETS export (D3.3)", "sheet CETS, keyframes 2019-2050"),
    ("Tallinn", "energy supply", "Supply_Data_Tallinn.xlsx", "domain-model output", "IESopt results Tallinn of 13 November 2025, sheet Yearly balance (Zenodo 10.5281/zenodo.17608699): capacities and supply 2019 / 2050", ""),
    ("Tallinn", "microclimate", "mc4_cal_tallinn.csv", "domain-model output", "PALM-4U land-cover class table (D3.3)", ""),
    ("Tallinn", "mobility", "abm_base_year/tallinn.json", "domain-model output", "ABM light base-year export (abm_base_year.py from ABM_base_year_Tallinn.xlsx)", ""),
    ("Tallinn", "mobility", "abm_base_year/abm_light_tallinn.csv", "domain-model output", "ABM light scenario export (reference, all measures, single measures; 2030/2040/2050)", "calibration targets"),
    ("Tallinn", "mobility", "mob_inputs.csv, mob_inp10.xlsx", "domain-model output", "inputs of Submodel_Mobility_v10.mdl", "audit only, not read at run time"),
    ("Granollers", "energy demand", "EN_MEADCityInput_0527_v6.xlsx", "assumed", "ICAEN/Ajuntament 2019, IDAE SPAHOUSEC III, PAESC targets (columns J/K of the workbook)", ""),
    ("Naples", "energy demand", "EN_MEADCityInput_Naples_D34a.xlsx", "domain-model output", "D3.4a, reconstructed by build_naples_d34a_xlsx.py", ""),
    ("Naples", "energy demand", "EN_MEADCityInput_Naples.xlsx", "assumed", "public-data estimate (build_naples_xlsx.py)", "superseded, not read"),
    ("Naples", "energy supply", "Supply_Data_Naples.xlsx", "domain-model output", "IESopt, D3.4a Tables A-19, A-24, A-25, A-26", "sheet provenance"),
    ("Naples", "mobility", "abm_base_year/naples.json", "domain-model output", "ABM light base-year export", ""),
    ("Naples", "mobility", "abm_base_year/abm_light_naples.csv", "domain-model output", "ABM light scenario export", "calibration targets"),
    ("South Westphalia", "energy demand", "EN_MEADCityInput_SouthWestphalia.xlsx", "domain-model output", "D3.5, reconstructed by build_southwestphalia_xlsx.py", "sheet provenance"),
    ("South Westphalia", "energy supply", "Supply_Data_SouthWestphalia.xlsx", "domain-model output", "IESopt, D3.5 Tables 15-22", "sheet provenance"),
    ("South Westphalia", "mobility", "abm_base_year/swf.json", "domain-model output", "ABM light base-year export (abm_base_year.py from ABM_base_year_SWF.xlsx)", ""),
    ("South Westphalia", "mobility", "abm_base_year/abm_light_swf.csv", "domain-model output", "ABM light scenario export", "calibration targets"),
    ("all", "mobility", "abm_base_year/abm_light_population.csv", "observed", "ABM light demand inputs (population per zone and scenario year)", ""),
    ("all", "mobility", "abm_base_year/abm_light_pricing_proxies.csv", "domain-model output", "ABM light in-area car vkm (Visum link filter)", ""),
]


def _default(f: dataclasses.Field):
    if f.default is not dataclasses.MISSING:
        return f.default
    if f.default_factory is not dataclasses.MISSING:
        return f.default_factory()
    return dataclasses.MISSING


def _fmt(name: str, v) -> str:
    if callable(v) and not isinstance(v, (dict, list, tuple)):
        try:
            v = v()
        except TypeError:
            return "function"
    if isinstance(v, str) and ("/" in v or "\\" in v) and Path(v).exists():
        return Path(v).name
    if name in ("initial_trip_rate", "initial_travel_speed", "trip_length_by_mode", "travel_time_by_mode"):
        return "table [zone x length class x mode]"
    if isinstance(v, dict) and v and all(isinstance(k, int) for k in v):
        keys = sorted(v)
        if len(keys) > 8:
            return f"series {keys[0]}-{keys[-1]}: " + "; ".join(f"{k}: {v[k]:.4g}" for k in (keys[0], keys[len(keys) // 2], keys[-1]))
        return "; ".join(f"{k}: {v[k]:g}" for k in keys)
    if isinstance(v, dict) and v and all(isinstance(x, dict) for x in v.values()) and all(
            isinstance(k, int) for x in v.values() for k in x):
        return "; ".join(f"{k}: [{_fmt(name, x)}]" for k, x in v.items())
    if isinstance(v, float):
        return f"{v:.0f}" if abs(v) >= 1000 else f"{v:.6g}"
    if isinstance(v, tuple):
        return "(" + ", ".join(f"{x:g}" if isinstance(x, (int, float)) else str(x) for x in v) + ")"
    return str(v)


# set equal to their dataclass default, but decided per city
ALWAYS = {(c, "logit_adjustment") for c in ("Tallinn", "Naples", "South Westphalia")}


def rows() -> list[dict]:
    out = []
    scan = logit_no_effect.load()
    for city, cfg in CITIES.items():
        for attr, sub in SUBMODELS.items():
            obj = getattr(cfg, attr)
            if obj is None:
                continue
            for f in dataclasses.fields(obj):
                v = getattr(obj, f.name)
                d = _default(f)
                if d is not dataclasses.MISSING and not callable(v) and v == d and not (city, f.name) in ALWAYS:
                    continue
                key = f.name if not (attr == "energy_supply" and f.name == "xlsx_path") else "xlsx_path:supply"
                typ, src, note = ANNOT.get((city, key), ANNOT.get((city, f.name), ANNOT_ALL.get(f.name, ("assumed", "TODO", ""))))
                if attr == "energy_supply" and f.name == "xlsx_path" and (city, key) not in ANNOT:
                    typ, src, note = "domain-model output", "IESopt capacities and supply (D3.3; table TODO)", ""
                extra = []
                if f.name in NEVER_READ:
                    extra.append(NEVER_READ[f.name])
                effect = scan.get(CITY_ID[city], {}).get(f.name, "") if attr == "mobility" else ""
                effect = effect if effect in NO_EFFECT else ""
                if effect == NO_EFFECT[0]:
                    extra.append(LOGIT_NOTE)
                if f.name == "policy_cycling_attractiveness" and cfg.mobility.cycling_resistance_reduction:
                    extra.append("no effect: the cycling lever acts through cycling_resistance_reduction")
                if f.name == "ev_bau_damping_pivot_year" and cfg.mobility.ev_bau_trajectory and "superseded" not in note:
                    extra.append("superseded by ev_bau_trajectory")
                note = "; ".join(x for x in [note, *extra] if x)
                assert typ in TYPES, (city, f.name, typ)
                out.append(dict(city=city, sub_model=sub, parameter=f.name, value=_fmt(f.name, v),
                                unit=UNITS.get(f.name, ""), type=typ, source=src, note=note, effect=effect))
        if cfg.mobility.network_capacity is None and city == "Granollers":
            out.append(dict(city=city, sub_model="mobility", parameter="network_capacity", value="None", unit="car trips/day",
                            type="assumed", source="D55 (common logit settings)",
                            note="440,000 of the v8 script replaced by None: no congestion speed factor"))
    for sub, name, unit, typ, src, note in SHARED:
        out.append(dict(city="all", sub_model=sub, parameter=name,
                        value=_fmt(name, getattr(cc.TALLINN.mobility, name)) if hasattr(cc.TALLINN.mobility, name) else "-",
                        unit=unit, type=typ, source=src, note=note))
    for city, sub, name, typ, src, note in FILES:
        out.append(dict(city=city, sub_model=sub, parameter=f"file {name}", value="-", unit="-", type=typ, source=src, note=note))
    return out


def summary(data: list[dict], exclude: tuple[str, ...] = ()) -> dict:
    """Counts per city and type, without the parameters whose column `effect` is in ``exclude``."""
    data = [r for r in data if r.get("effect", "") not in exclude]
    c = Counter((r["city"], r["type"]) for r in data)
    todo = Counter(r["city"] for r in data if "TODO" in r["source"])
    return {city: {**{t: c[(city, t)] for t in TYPES}, "source TODO": todo[city]} for city in [*CITIES, "all"]}


def main() -> int:
    data = rows()
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["city", "sub_model", "parameter", "value", "unit", "type", "source", "note",
                                             "effect"], restval="")
        w.writeheader()
        w.writerows(data)
    for city, counts in summary(data).items():
        print(city, counts)
    for ex in (NO_EFFECT[:1], NO_EFFECT):
        print("without " + " and ".join(f'"{x}"' for x in ex) + ":")
        for city, counts in summary(data, exclude=ex).items():
            print(city, counts)
    print(f"{len(data)} rows -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
