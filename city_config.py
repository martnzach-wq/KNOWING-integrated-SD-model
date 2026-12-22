"""
city_config.py

Generic CityConfig structure for the KNOWING integrated urban simulation
framework (Mobility + Energy Demand + Energy Supply, 2019-2050).

This module defines the parameters that differ between cities so that the
three submodels (mobility.py, energy_demand.py, energy_supply.py) can run
unchanged across cities -- only the CityConfig instance changes.

Two cities are defined here:
    - TALLINN   : the original reference city, Vensim-faithful baseline
    - GRANOLLERS: v8 (PLATER PV correction), Mediterranean adaptation case

Naples is intentionally NOT included yet (separate follow-up step).
"""

from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path

# Portable data directory: all XLSX inputs are expected alongside this file
# (or in a ./data subdirectory, checked as a fallback), the same convention
# used in granollers_model_handoff.zip so the model runs regardless of the
# working directory it's launched from.
_THIS_DIR = Path(__file__).resolve().parent


def _resolve_data_path(filename: str) -> str:
    candidates = [_THIS_DIR / filename, _THIS_DIR / "data" / filename]
    for c in candidates:
        if c.exists():
            return str(c)
    # fall back to the bare filename (lets the caller's own error surface
    # if truly missing, rather than masking it with a misleading path)
    return filename



MODES = ["car", "car passenger", "public transport", "bicycle", "walk"]
CAR_MODES = ["car", "car passenger"]
ACTIVE_MODES = ["bicycle", "walk"]
NON_CAR_MODES = ["public transport", "bicycle", "walk"]
TRIP_LENGTHS = ["short", "medium", "long"]
TRAFFIC_TYPES = ["internal", "origin destination"]
COPING_TYPES = [
    "Active Antagonists",
    "Beneficent Believers",
    "Concerned Compliers",
    "Doubting Distressed",
    "Empathic Engagers",
    "Fierce Forerunners",
]

YEARS = list(range(2019, 2051))


@dataclass
class MobilityConfig:
    """Mobility submodel (Submodel_Mobility_v10.mdl) parameters."""

    # HB Population[traffic type] -- internal, origin destination
    population_internal: float
    population_od: float

    # TR InitialTripLength[traffic type, trip length] -- centroid distances (km)
    # order: [internal_short, internal_medium, internal_long],
    #        [od_short, od_medium, od_long]
    initial_trip_length_internal: tuple  # (short, medium, long) km
    initial_trip_length_od: tuple

    # TR InitialTripRate[trip length, traffic type, mode] -- trips/person/day
    # shape: {traffic_type: {trip_length: [5 values, mode order = MODES]}}
    initial_trip_rate: dict

    # TR InitialTravelSpeed[mode, trip length, traffic type] -- km/h (empirical, used
    # ONLY for the alternative mode-specific trip-length derivation, not in the
    # original Vensim model)
    initial_travel_speed: dict

    # CopingTypesDistribution[coping type] -- must sum to 1.0, order = COPING_TYPES
    coping_type_distribution: tuple

    # CL Cooling degree days -- original Vensim default is 100. Tallinn's
    # Baltic climate is far lower (Estonia ~15-40 CDD); Granollers used 380
    # (Mediterranean, PVGIS/Catalan climate data).
    cooling_degree_days: float
    # CDD per year from MAED-City (CETS, including the full pathway); None: constant
    cooling_degree_days_trajectory: Optional[dict] = None
    # CDD the cooling rows of the energy demand refer to (e.g. the CETS path of MAED-City) when the trajectory comes
    # from another climate run; None: the trajectory itself (cooling follows only the microclimate measures)
    cooling_degree_days_reference: Optional[dict] = None

    # Whether to apply the Granollers-style GC-neutral BaseAttr compensation
    # for the CDD term. Only relevant if cooling_degree_days is high enough
    # to distort BAU mode choice; decided empirically per city.
    apply_cdd_baseattr_compensation: bool = False

    # Policy time series, each as {year: value} for years 2019/2030/2040/2050
    # (Vensim GET XLS Lookup style sparse keyframes; linear-interpolated)
    policy_car_costs_fuel: dict = field(default_factory=dict)
    policy_car_costs_ev: dict = field(default_factory=dict)
    policy_capacity_adaptation: dict = field(default_factory=dict)
    policy_parking_cost_adaptation: dict = field(default_factory=dict)
    policy_area_toll: dict = field(default_factory=dict)
    policy_road_pricing: dict = field(default_factory=dict)
    policy_cycling_attractiveness: dict = field(default_factory=dict)
    policy_pt_traveltime_adaptation: dict = field(default_factory=dict)
    policy_distance_adaptation: dict = field(default_factory=dict)
    policy_car_passenger_attractiveness: dict = field(default_factory=dict)
    policy_ev_adoption_adaptation: dict = field(default_factory=dict)

    # Population net increase per year and traffic type (Vensim HB PopNetIncrease, which is per month),
    # {year: value}. Tallinn's original .mdl had nonzero growth; Granollers
    # used zero growth for both zones by explicit decision.
    pop_net_increase_internal: dict = field(default_factory=dict)
    pop_net_increase_od: dict = field(default_factory=dict)

    # Whether area toll / PI is applicable at all (Granollers: excluded,
    # city too small for cordon infrastructure)
    area_toll_applicable: bool = True

    # EV adoption ceiling trajectory override {year: percent}, PI=1 scenario
    ev_pi_trajectory: Optional[dict] = None
    # reference (BAU) EV fleet share in percent, {year: value}; replaces the damped BAU curve (D59)
    ev_bau_trajectory: Optional[dict] = None
    # logit mode choice: trend of the reference as a utility shift of a mode against the car ({mode: {year:
    # value}}, interpolated), fitted to the ABM light reference where it drifts without measures; empty: none
    reference_utility_trend: dict = field(default_factory=dict)
    # traffic types the trend applies to; residents' trips only for a trend fitted to a survey of residents
    reference_utility_trend_traffic_types: tuple = ("internal", "origin destination")

    # If set, BAU follows a damped version of the PI=1 EV curve from this
    # pivot year onward (see mobility.py run() docstring). None = same EV
    # curve applies regardless of scenario (Granollers' original script
    # only documents a single PI=1 EV trajectory, no separate BAU case).
    ev_bau_damping_pivot_year: Optional[int] = None

    # Mode-specific empirical trip length override (the "v8 fix"),
    # {traffic_type: {mode: km}}. None = not available / not used.
    mode_specific_trip_length: Optional[dict] = None
    # ABM light base year (D47): trip length (km) and door-to-door travel time (h) per zone,
    # length class and mode; when set, cost, travel time and pkm use them instead of the
    # class centroid and the speed function
    trip_length_by_mode: Optional[dict] = None
    # coping types respond to the push levers (capacity, road pricing, area toll) in proportion to
    # their compliance with parking-space removal, as for parking (D48)
    push_levers_by_compliance: bool = False
    # mode choice: "flow" (pairwise flows of the Vensim model) or "logit" (D51): each length class,
    # zone and coping type adjusts by logit_adjustment per year towards the pivot-point logit
    # s* = s0 exp(-logit_scale (GC - GC0)) / sum, with s0 and GC0 of the base year
    mode_choice: str = "flow"
    logit_scale: float = 0.3  # 1/EUR
    logit_adjustment: float = 0.5  # share of the gap closed per year
    # mode split of the trips of new residents (Vensim TR DemandIncreasePop): "base_year" splits them as the
    # base-year trips, "current" as the trips of the previous year; both keep the base-year trips per person.
    # "base_year" kept by decision of Martin Zach, 18 December 2026 (paper Task G1: at most 0.1 pp difference)
    new_resident_split: str = "base_year"
    # road pricing charged on the in-city part of OD trips only (km); None charges the full length
    road_pricing_od_km: Optional[float] = None
    # scale of the charged km so that the mean charged km per car trip equals ABM light's in-area car
    # vkm per car trip (abm_base_year/abm_light_pricing_proxies.csv, reference 2040; D53)
    road_pricing_km_scale: float = 1.0
    # share of car trips entering the area-toll zone (exposure, D57); 1 keeps the calibrated factors of the
    # demonstrators, which contain their own exposure
    area_toll_affected_share: float = 1.0
    # trips shortened by the 15-minute city choose their mode anew with the mode split of the
    # shorter class (zone and coping type); False keeps their mode
    shorter_trips_rechoose_mode: bool = False
    # street greening acts with the PI and the factor "street_green" (D55); False keeps it in the reference
    street_green_by_pi: bool = False
    # settlement structure for the choice of transfer donors (D56): "monocentric" (one urban core with its
    # surroundings) or "polycentric_rural" (rural area with several smaller towns)
    spatial_structure: str = "monocentric"
    # scale of the coping-type value-of-time profile (1 = +/-3 of 15 EUR/h, i.e. up to +/-20 %)
    value_of_time_profile_scale: float = 1.0
    travel_time_by_mode: Optional[dict] = None

    # ------------------------------------------------------------------
    # Generalised-cost formula parameters (added for Granollers migration
    # -- these were previously hardcoded inside mobility.py's
    # _generalised_cost, fine for a single city but not generic across
    # cities whose real GC formulas differ structurally, not just in
    # constants).
    # ------------------------------------------------------------------

    # TR_BaseAttr[mode, traffic_type] -- base attractiveness, genuinely
    # 2D (differs by internal vs. origin-destination zone). Order of modes
    # matches MODES; order of traffic types matches TRAFFIC_TYPES.
    # None = use the simple flat-per-mode Tallinn-style default inside
    # mobility.py (kept for backward compatibility with the Tallinn run).
    base_attr_by_mode_and_zone: Optional[dict] = None  # {mode: (internal_val, od_val)}

    # TR_AttrDistinction -- scalar multiplier on the coping-type
    # attractiveness profile (Granollers: 0.22142; Tallinn's original
    # translation used an implicit 1.0).
    attr_distinction: float = 1.0

    # Value-of-time: VoT_base + VoT_dist * profile[coping_type].
    # Tallinn's original translation effectively used base=15, dist=1.0
    # with a different profile shape; Granollers uses base=5.09502,
    # dist=0.1. Both are now explicit, city-specific parameters.
    value_of_time_base: float = 15.0
    value_of_time_dist: float = 1.0
    value_of_time_profile: tuple = (3.0, -2.0, 2.0, -3.0, -1.0, 1.0)

    # Street-green policy lever (Granollers-specific; Tallinn's .mdl has
    # no equivalent -- defaults to 0/inactive for cities that don't use it)
    policy_street_green: dict = field(default_factory=dict)

    # Network capacity (trips/day) used for the car congestion speed-factor
    # csf = max(0.05, 1 - total_car_trips/capacity). None = no congestion
    # speed penalty applied (Tallinn's original translation used constant
    # free-flow speed; Granollers uses TR_NetworkCapacity=440,000).
    network_capacity: Optional[float] = None

    # Per-zone PT cost override (Granollers: TR_Cost_PT = [0.0, 0.72] for
    # [internal, origin destination]). None = use the Tallinn-style
    # internal=0/OD=0.72 default already in mobility.py.
    pt_cost_by_zone: Optional[tuple] = None

    # Car cost per km (fuel/EV), as flat constants rather than a lookup
    # series, for cities (like Granollers) whose .mdl encodes these as
    # fixed scalars rather than a time-varying policy series. None = use
    # the policy_car_costs_fuel/ev time series instead.
    car_cost_per_km_fuel_constant: Optional[float] = None
    car_cost_per_km_ev_constant: Optional[float] = None

    # Parking cost baseline (EUR/trip). Tallinn's .mdl value is 1.5;
    # Granollers' is 0.18 -- different enough to need to be configurable
    # rather than hardcoded.
    parking_cost_base: float = 1.5

    # Access time by mode, in hours (TR_AccessTime[zone, mode] in
    # Granollers' script: car=0.15, car_passenger=0.10, PT=0.20, bike/walk=0
    # -- note this is DIFFERENT from the flat Tallinn-style default
    # hardcoded in mobility.py, which must not be silently reused for
    # other cities). {mode: (internal_val, od_val)}. None = use the
    # Tallinn-style flat default already in mobility.py.
    access_time_by_mode: Optional[dict] = None

    # Multiplier on TR_ModeChangeElasticity (see mobility.py run()
    # docstring for full justification). Calibrated per city against
    # known reference checkpoints since the raw elasticity makes PI=1
    # mode-share dynamics collapse too aggressively when every policy
    # lever applies at full simultaneous strength.
    mode_change_damping: float = 1.0
    # weight each pairwise mode change by N x share of the destination mode within its length
    # class, zone and coping type (linearised logit cross-elasticity, D43); False keeps the
    # unweighted Vensim flow
    mode_change_destination_weighting: bool = False
    # blend of the weighted (1) and unweighted (0) flow: weight = 1 - a + a * N * share
    mode_change_destination_blend: float = 1.0
    # coping types start from their own mode split, exp(theta * attractiveness profile) raked to
    # the city totals; theta from the odds ratio of car use of type A (D1.3: 62 % against 45.7 %
    # mean of the six survey countries) (D45)
    initial_split_by_coping_type: bool = False
    coping_car_odds_ratio_type_a: float = 1.93
    # class-R calibration offsets on the attractiveness per mode, fitted to the ABM light
    # reference and optimised trajectories (regsim: sd_knowing.recalibrate_class_r)
    attr_offset: dict = field(default_factory=dict)
    # heat effect on active modes and PT (mobility._heat_transfer): share of a mode's trips
    # that move to motorised modes per cooling degree day of the year, relative to 2019
    heat_active_per_cdd: float = 0.02 / 365
    # TR Cal <lever> of Submodel_Mobility_v10.mdl: one calibration factor per intervention
    # (area_toll, road_pricing, parking, capacity, cycling, pt_traveltime, distance, car_passenger),
    # fitted to the single-measure effects of the transport domain model; missing keys = 1
    lever_calibration: dict = field(default_factory=dict)
    # strategy dashboards and backcasting: multiple m of each lever's policy intensity (PI_x = PI x m), keys
    # capacity, parking, area_toll, road_pricing, cycling, pt_traveltime, distance, car_passenger, ev, street_green;
    # ev_tempo: tempo of the full-policy EV path (year t takes its fleet share of 2019 + (t - 2019) x m, held at the
    # 2050 value); missing keys = 1 (empty: every lever at the scenario PI)
    lever_pi: dict = field(default_factory=dict)
    # behaviour model (D1.3): compliance probability per coping type for the parking measure
    # ("Parking spaces are removed to create space for trees and green space", D3.3 Table 30);
    # the parking change acts on each coping type relative to the population-weighted compliance
    parking_compliance_by_type: Optional[tuple] = (0.1445, 0.2743, 0.3246, 0.3093, 0.4783, 0.4774)
    # cycling optimisation as reduction of the perceived bicycle travel time ({year: fraction}, ABM light
    # "overall resistance reduction"); None keeps the former additive attractiveness term
    cycling_resistance_reduction: Optional[dict] = None
    # perceived walk/bicycle time bonus of traffic calming ({mode: {year: fraction}}, capacity lever) and of
    # the 15-minute city for short trips (distance lever), ABM light measure tables
    traffic_calming_time_bonus: Optional[dict] = None
    fifteen_minute_time_bonus: Optional[dict] = None
    # behaviour model: compliance with a ban on the sale of combustion-engine cars per coping type
    # (D3.3 Table 30); the EV gap between full policy and BAU scales with the population-weighted
    # compliance relative to the 2019 coping-type distribution
    ev_ban_compliance_by_type: Optional[tuple] = (0.1155, 0.2960, 0.4465, 0.3854, 0.6111, 0.7005)
    # optional coping-type distribution in 2050 (behaviour scenario of the deliverables); linear from 2019
    coping_type_distribution_2050: Optional[tuple] = None
    heat_pt_per_cdd: float = 0.01 / 365


@dataclass
class EnergyDemandConfig:
    """Energy demand submodel (MAED-City XLSX lookup) parameters."""

    xlsx_path: str
    sheet_name: str = "CETS"
    # whether household space heating is broken out by Biomass/Solar/DH/
    # electric/fossil (Tallinn CETS layout) vs. an aggregate format
    detailed_heating_breakdown: bool = True
    # rows of the CETS sheet replaced by external pathways (e.g. a local strategy), {label: {year: GWh}};
    # years between the given ones are interpolated (D57)
    overrides: dict = field(default_factory=dict)
    # energy levers (D2.4 Table 14, D58): each sector group moves between its reference (BAU) trajectory and
    # the CETS row by PI x policy_energy[group](t); the BAU trajectory is the 2019 row grown at bau_growth[group]
    # per year with the 2019 carrier shares (MAED-City BAU results of D3.x). Groups: households, services,
    # industry, freight, transport_other. Without bau_growth a group follows the CETS row in every pathway.
    bau_growth: dict = field(default_factory=dict)
    # rows whose reference (BAU) trajectory is the CETS row times a ratio instead of the grown 2019 row, {key:
    # {year: BAU / CETS}} with ratio 1 in 2019, interpolated; for rows the MAED-City BAU drives otherwise than its
    # sector group, e.g. household cooling from the AC share and specific cooling requirement of the BAU. Empty: off
    bau_row_ratio: dict = field(default_factory=dict)
    policy_energy: dict = field(default_factory=dict)
    # space heating follows the heating degree days of the run (climate response of heat demand): every
    # household space-heating row and hdd_services_heating_share of the service rows are scaled by
    # HDD(t) / hdd_reference. Empty trajectory: no scaling (heat demand independent of the climate).
    heating_degree_days_trajectory: dict = field(default_factory=dict)  # {year: HDD}, interpolated
    hdd_reference: float | dict = 0.0  # HDD the heating rows refer to: a constant or {year: HDD}, interpolated
    hdd_services_heating_share: float = 0.0  # share of the service rows that is space heating
    # strategy dashboards and backcasting: the gap between the reference and the CETS rows of a sector group split
    # into a volume part (total demand of the group: efficiency, refurbishment) and a carrier-mix part (fuel switch,
    # electrification), each scaled by its own multiple: {group: {"volume": m, "mix": m}}. Row r of the group:
    # bau_r + I x (m_volume x (C - B) x sC_r + m_mix x B x (sC_r - sB_r)), B, C the group totals and sB, sC the
    # shares of the reference and CETS rows; with both multiples 1 this is the linear path bau_r + I x (cets_r -
    # bau_r) exactly. An optional "mix_tempo" (default 1) brings the CETS shares sC forward in time: year t uses the
    # shares of 2019 + (t - 2019) x tempo, held at the 2050 mix once reached, in both parts, so no row turns negative.
    # Empty: no split.
    lever_split: dict = field(default_factory=dict)


@dataclass
class EnergySupplyConfig:
    """Energy supply submodel (Submodel_EnergySupply_v4.mdl) parameters."""

    xlsx_path: Optional[str] = None
    has_district_heating: bool = True
    # supply levers (D2.4 Table 14: ES PV increase, ES new wind/hydro/heatpumps/electrboilers; D58): capacities
    # and supplies move from their 2019 value towards the IESopt 2050 value by PI x policy_supply[group](t);
    # groups: pv, wind, hydro, district_heating, electrolysis, other. Empty: every group at full intensity.
    policy_supply: dict = field(default_factory=dict)
    # True: the electricity of the electrolysers follows the hydrogen demand of the energy demand run (the IESopt
    # path x the run's hydrogen demand / that of the CETS rows) instead of the electrolysis lever
    electrolysis_follows_h2_demand: bool = False
    # Grid emission factor trajectory, kg CO2/kWh, {year: value}
    grid_emission_factor: dict = field(default_factory=dict)
    # PLATER-style planning-grounded PV target by 2050 (MWp), None = not applicable
    plater_pv_target_2050: Optional[float] = None

    # For cities without a real multi-technology capacity XLSX (e.g.
    # Granollers, whose supply side is a handful of scalar interpolations
    # rather than Tallinn's ES_inputs.xlsx table): a function that returns
    # the SAME {category: {item: (val_2019, val_2050)}} structure
    # _read_supply_xlsx() would produce from a real file. When set,
    # xlsx_path is ignored and this is used instead, so run_energy_supply()
    # itself needs no per-city branching.
    synthetic_supply_data: Optional[object] = None  # Callable[[], dict]

    # Whether local fossil-fuelled power generation force-phases-out after
    # 10 years (Tallinn's .mdl behaviour: "Assumption: Preference over
    # importing; but anyway zero after 10y" -- appropriate for peaker
    # plants filling a temporary gap). Granollers' Gas CHP is a real,
    # ongoing combined-heat-and-power plant that runs throughout 2019-2050
    # (declining capacity 15->2 MW, never force-zeroed) -- so this is a
    # per-city, explicit choice rather than a hardcoded assumption.
    # Whether local fossil generation dispatches as a FIXED schedule
    # (Granollers' Gas CHP: PP_CHP = IC_GasCHP*2.0, runs at its own
    # capacity-determined output regardless of demand, with grid import
    # absorbing any mismatch) vs. DEMAND-FILLING (Tallinn's peakers: fills
    # the residual gap between demand and other local sources, capped by
    # installed capacity). This is a genuine dispatch-logic difference,
    # not just a parameter -- per-city, explicit.
    fossil_power_dispatch_mode: str = "demand_filling"  # or "fixed_schedule"

    # demand-filling fossil capacity falls by this share of its stock each year (Vensim ES phase out fosssile =
    # ES InstalledCapacity fossile / 10); 0: the capacity follows the supply table only
    fossil_power_decay_per_year: float = 0.1

    # district heat also from heat imports (DH Import), heat-only biomass boilers (DH Biomass Boiler) and fossil CHP
    # plants (Natural Gas CHP, Peat CHP) of the supply table: in this order they fill the gap between the heat demand
    # and the other sources, each at most its stated or capacity-scaled output, before the electric boilers take the
    # rest. No emissions of their own: the CHP fuel is counted with the CHP electricity (fossil_power_emission_factor),
    # biomass and imports carry none. False: as the Vensim model, which reads none of these rows and gives their heat
    # to the electric boilers
    dh_chp_boiler_import_heat: bool = False

    # Local fossil power emission factor, kg CO2/kWh. Tallinn's .mdl uses
    # a blended 0.55 (oil/gas/peat/biogas mix); Granollers' script uses
    # 0.45 kt/GWh specifically for its single Gas CHP technology (the
    # units are equivalent: 0.45 kt/GWh = 0.45 kg/kWh).
    fossil_power_emission_factor: float = 0.55
    # Accounting of district heat emissions: DH boilers by fuel input (heat / efficiency; 1.0 = by heat output) and
    # the fossil part of the waste CHP, t CO2 per GWh of its heat and power output (0 = waste counted as renewable)
    dh_boiler_efficiency: float = 1.0
    waste_fossil_ef_t_per_gwh: float = 0.0
    # direct CO2 of fossil fuels (t/GWh): weighted IPCC 2006 defaults over the fuels of the city's
    # MAED-City energy balance (gas 202, gas oil/diesel 267, gasoline 250, jet 257, LPG 227, coal 341);
    # 270 for both is the former uniform value
    fuel_ef_transport_t_per_gwh: float = 270.0
    fuel_ef_other_t_per_gwh: float = 270.0


@dataclass
class TransportEnergyConfig:
    """Conversion of passenger-km to final energy (energy_demand.py). The mobility
    submodel reports car + car-passenger kilometres; vehicle-km = pkm / load_factor."""
    car_fossil_kwh_per_vkm: float
    car_electric_kwh_per_vkm: float
    load_factor: float
    pt_internal_kwh_per_pkm: float = 0.040
    pt_od_kwh_per_pkm: float = 0.050
    # share of trips crossing the city boundary counted in the city's energy balance
    # (GPC induced-activity method: 0.5; 1.0 counts all OD traffic)
    od_energy_share: float = 1.0
    # share of biofuels and hydrogen in the non-electric car and other passenger transport fuels,
    # keyframes {year: share} (MAED-City); the rest is fossil
    non_fossil_fuel_share: dict = field(default_factory=dict)
    # True: vehicle-km = car-driver km (the car occupancy follows the mode choice); False: (car + passenger km) /
    # load_factor
    vkm_from_driver_km: bool = False
    # specific consumption of fossil-fuelled cars relative to car_fossil_kwh_per_vkm, keyframes {year: index};
    # empty: constant
    car_fossil_efficiency_index: dict = field(default_factory=dict)


@dataclass
class MicroclimateConfig:
    """Microclimate submodel (Submodel_MicroClimate_v4.mdl), see microclimate.py."""
    calibration_csv: Optional[str] = None  # PALM-4U class table; None: CDD from MAED-City only
    beta: Optional[float] = None  # relative CDD change per K; None: cross-calibrated (Tallinn)
    # levers (D2.4 Table 15: PI LU PlantTrees, PI LU Unseal; D60), decoupled from traffic calming by default:
    # share of the PALM-4U pathway per year, or natural units; empty: full pathway
    policy_plant_trees: dict = field(default_factory=dict)
    policy_unseal: dict = field(default_factory=dict)
    plant_trees: dict = field(default_factory=dict)  # trees planted against 2019 (cumulative count)
    unseal_ha: dict = field(default_factory=dict)  # sealed area removed against 2019, ha (needs city_area_km2)
    city_area_km2: Optional[float] = None
    # "traffic_calming": all features follow the PI and drop out with the traffic-calming lever (pathway
    # coupling of D2.4 Table 14, the behaviour before D60); None: decoupled
    coupling: Optional[str] = None
    # share of the city area per land-cover class (class name as in the calibration table, % of city area): the
    # calibration (lambda, class shifts, beta) stays that of the table, city averages use these shares (transfer)
    class_area_pct: dict = field(default_factory=dict)
    # scale of the feature effects per output ({"tmax": k, "tmin": k}), fitted to the PALM-4U scenario rasters
    # within the city boundary; the CDD coupling (beta) is cross-calibrated after the scaling, so the CDD stay unchanged.
    # Empty: the effects of the class-table fit
    output_scale: dict = field(default_factory=dict)
    # estimator of lambda (microclimate.calibrate): "within" (class fixed effects), "pooled" (the structure of
    # Submodel_MicroClimate_v4.mdl, one shift per output) or "joint" (pooled levels and within changes, the changes
    # weighted by change_weight)
    fit_method: str = "within"
    change_weight: float = 1.0
    # lambda per output given instead of fitted ({"tmax": [sealed, buildings, young trees, mature trees], ...}),
    # e.g. the published Vensim calibration mc1.cin; empty: fitted with fit_method
    lam: dict = field(default_factory=dict)
    # True: building heights follow the PALM-4U pathway at every PI, i.e. the urban development of the scenarios
    # belongs to the reference and is no measure; False: they follow the PI like the other features
    development_in_reference: bool = False
    # unsealing that follows the uptake path (0..1) of a flooding measure (flooding.measure_uptake) and the PI, in ha
    # at full uptake; the same measure then acts on flood storage and on the microclimate. None: off
    unseal_uptake_measure: Optional[str] = None
    unseal_ha_at_full_uptake: float = 0.0
    # True: the CDD trajectory (MAED-City CETS) already contains the cooling of the full pathway (Tallinn, D3.3), so
    # the model removes it below PI 1; False: the trajectory has no measure effect and the cooling is applied on top
    cdd_includes_pathway: bool = True


@dataclass
class HeatHealthConfig:
    """Heat-health submodel (heat_health.py): climate driver -> canopy microclimate per land-cover class ->
    age-specific DLNM -> AC, heat-action plan and passive cooling -> heat-attributable deaths per year.
    The data files and the city parameters come from the city configuration; the defaults are structural
    (column labels) or literature values."""
    rr_csv: str  # DLNM lookup: columns age, T, logRR (+ draws s1..sN)
    week_profile_csv: str  # share of annual deaths per ISO week, one column per age group
    rates_csv: str  # annual death rate per person by age group (index = age group, column rate_per_person)
    population_csv: str  # population by age group and year (index = year)
    climate_file: str  # climate driver (csv or parquet): gcm, ssp, year, heat_days, tropical_nights,
    # jja_tmax_mean, jja_tmin_mean, wk_<T> (expected weeks per year with weekly mean T in [T, T + 0.5))
    class_state_csv: str  # per land-cover class: area_km2, pct_area, sealed_pct, bldg_area_pct, bldg_height,
    # young_trees_raw, mature_trees_raw and the population columns of `class_population`
    lambda_json: str  # microclimate coefficients {"posterior_mean": {tmax|tmin: {sealed, height, canopy}}}
    ac0: float  # AC household share in the base year
    ac_r0: float  # logistic AC diffusion rate at hd_ref heat days
    hd_ref: float  # heat days of the diffusion fit period
    crown_m2: dict  # crown area of existing trees {"young": m2, "mature": m2}
    crown_growth: tuple  # planted trees: crown diameter d0 (m), growth (m/yr), maximum crown area (m2)
    climate_gcm: str = ""  # driver member, e.g. a GCM name of the climate file
    climate_ssp: str = "ssp370"
    climate_station: Optional[str] = None  # filter on a column "station" when given
    base_year: int = 2025  # calibration state of the DLNM and the class temperatures
    end_year: int = 2050
    # age group -> (DLNM curve label in rr_csv, column of week_profile_csv)
    age_curves: dict = field(default_factory=lambda: {"0-64": ("d0", "sh0"), "65-74": ("d6574", "sh6574"), "75+": ("d75", "sh75")})
    # age group -> population columns of class_state_csv (exposure weights per class)
    class_population: dict = field(default_factory=lambda: {"0-64": ("pop_0_14", "pop_15_64"), "65-74": ("pop_65p",), "75+": ("pop_65p",)})
    warm_weeks: tuple = (22, 35)  # ISO weeks of the mean weekly baseline deaths
    # cold-attributable deaths (off by default): DLNM curves of the cold side (columns age, T, logRR; labels as in
    # age_curves), the cold season (ISO weeks, wrapping the turn of the year) and the climate driver's histogram of
    # cold-season weekly mean temperatures (columns cold_bin_prefix + lower bin edge, bin width cold_bin_width)
    cold_rr_csv: Optional[str] = None
    cold_weeks: tuple = (44, 13)
    cold_bin_prefix: str = "wkc_"
    cold_bin_width: float = 1.0
    street_classes: tuple = ()  # classes receiving street trees and street unsealing
    dense_classes: tuple = ()  # classes receiving courtyard trees and courtyard unsealing (split by area)
    street_exposure_share: float = 0.3  # share of residents' outdoor exposure in the adjacent street space
    population_from_city: bool = False  # True: age groups scaled to the model population of the city
    # response parameters
    beta_ac: float = 0.0040  # fractional reduction of attributable deaths per pp of cooled households (Sera et al. 2020)
    hap_eff: float = 0.252  # reduction by a fully implemented heat-prevention plan (meta-analysis, 25.2 %); with
    # explicit parts (care facilities, cool zones) the effect of the rest of the plan
    care_share: dict = field(default_factory=dict)  # age group -> share of its baseline deaths in care facilities
    care_cooled0: float = 0.0  # share of care-facility residents in cooled rooms in the base year
    cool_zone_places0: float = 0.0  # cool-zone places per hot day in the base year
    cool_zone_hours_share: float = 0.25  # share of a hot day a visitor spends in a cool zone
    cool_zone_groups: tuple = ()  # age groups using the cool zones
    hap0: float = 0.5  # heat-action-plan implementation in the calibration period
    hap_tau: float = 3.0  # years to implement a new target
    shade_dT: float = 0.5  # K lower effective exposure for a fully shaded stock
    green_phi: float = 0.5  # effectiveness of building greening relative to external shading
    shading_base_rate: float = 0.003  # share of dwellings shaded or retrofitted per year without measures
    ac_max: float = 0.60  # AC saturation
    adapt_alpha: float = 0.0  # share of the summer warming against adapt_ref_year absorbed by acclimatisation
    adapt_ref_year: int = 2020
    mortality_trend: float = 0.0  # annual change of the age-specific death rates
    tree_mortality: float = 0.0  # annual loss of planted trees
    ages_scale: float = 1.0  # level factor on all heat deaths
    climate_shift_k: float = 0.0  # K added to every weekly temperature (observation-anchored variant)
    heat_days_shift: float = 0.0  # heat days added with climate_shift_k
    draw: Optional[int] = None  # DLNM coefficient draw (None: central curve)
    # levers: yearly series {year: value}, interpolated between keyframes (`CityConfig.interpolation`), flat outside; empty = neutral
    street_trees: dict = field(default_factory=dict)  # trees planted per year in street space
    courtyard_trees: dict = field(default_factory=dict)  # trees planted per year in the dense classes
    unseal_street_pp: dict = field(default_factory=dict)  # pp of street-class area unsealed per year
    unseal_dense_pp: dict = field(default_factory=dict)  # pp of dense-class area unsealed per year
    hap_target: dict = field(default_factory=dict)  # heat-action-plan implementation target (0..1)
    shading_rate: dict = field(default_factory=dict)  # share of dwellings shaded per year (incl. the base rate)
    greening_rate: dict = field(default_factory=dict)  # share of dwellings with roof/facade greening per year
    ac_growth_mult: dict = field(default_factory=dict)  # multiplier on AC diffusion (restraint < 1)
    dc_share: dict = field(default_factory=dict)  # share of dwellings connected to district cooling
    care_cooled: dict = field(default_factory=dict)  # share of care-facility residents in cooled rooms
    cool_zone_places: dict = field(default_factory=dict)  # cool-zone places per hot day
    # household cooling electricity from the AC share (energy demand row hh_cooling_electric); 0: the row of the
    # energy-demand table is kept
    ac_kwh_per_household: float = 0.0  # electricity per AC household and year at cdd_ref
    households_per_person: float = 0.5
    cdd_ref: Optional[float] = None  # cooling degree days of ac_kwh_per_household
    dc_elec_factor: float = 0.5  # electricity per district-cooled dwelling relative to split AC
    # energy-demand row that already books AC electricity in the observed years (e.g. space heating in a useful-
    # energy analysis): the AC part is moved out of it, as observed up to cooling_anchor_year and per capita after
    cooling_booked_in: Optional[str] = None
    cooling_anchor_year: Optional[int] = None


@dataclass
class LandUseConfig:
    """Land use sub-model (landuse.py): CLUMondo carbon sink and land-based measures (South Westphalia)."""

    xlsx_path: str
    afforestation: str = "gradual"  # CLUMondo afforestation run: "gradual" (to 2050) or "fast" (by 2030)
    # share of each measure of the pathway by year ({year: share}, interpolated); empty: the full measure
    policy_afforestation: dict = field(default_factory=dict)
    policy_backlanes: dict = field(default_factory=dict)
    policy_mixed_forest: dict = field(default_factory=dict)
    # one-off land carbon loss per new wind turbine (tC); fitted to the CLUMondo run (landuse.fit_wind_loss); D3.5
    # Table 6 states 684 tC
    wind_loss_tc_per_turbine: float = 3543.0
    # time profile of the loss: "one_off" (all in the construction year, as the CLUMondo run) or "direct_and_edge"
    # (wind_direct_tc_per_turbine in the construction year, the rest evenly over wind_edge_years, D3.5 p. 13)
    wind_loss_profile: str = "one_off"
    wind_direct_tc_per_turbine: float = 684.0
    wind_edge_years: int = 25
    # fuelwood indicator: rotation (years over which the fuel assortment of D3.5 Table 2 is harvested), energy per m3
    # of fuelwood and the total efficiency of the biomass CHP plants [A]
    rotation_years: float = 100.0
    fuelwood_mwh_per_m3: float = 2.0
    biomass_chp_efficiency: float = 0.85


@dataclass
class FloodingConfig:
    """Flooding sub-model (flooding.py): the Simile event model of the KNOWING flooding sub-model on a design event
    per year, scaled to the SFINCS flooded areas of the city. Lever series are {year: value}, interpolated; empty:
    the value of the event parameters."""

    event_csv: str = ""  # design event: index; Scenario; time (h); rain (mm/h); average sea level (m)
    area_ref_km2: float = 0.0  # flooded area of the city in the reference state (SFINCS, depth >= 0.05 m)
    area_30cm_ref_km2: float = 0.0  # flooded area deeper than 0.3 m in the reference state
    elasticity: float = 1.0  # flooded area ~ peak depth ** elasticity
    event: Optional[object] = None  # flooding.EventParameters; None: the values of the published Simile file
    dt: float = 0.1  # Euler step (h), as the Simile run settings
    rain_scale: dict = field(default_factory=dict)  # design rain factor by year (climate driver)
    sea_level_rise_m: dict = field(default_factory=dict)
    depaving: dict = field(default_factory=dict)  # share of the area moved from grey to permeable
    permeable_grey: dict = field(default_factory=dict)  # share of grey areas made permeable
    tank_m3_per_ha: dict = field(default_factory=dict)  # building rainwater tanks
    roof_mm: dict = field(default_factory=dict)  # roof retention (green roofs)
    drainage_maintenance: dict = field(default_factory=dict)  # 0-1
    # volume-curve mode (off with volume_ref_million_m3 None): SFINCS flood volume of the reference state, volume-area
    # curves {million m3: km2}, storage volume of SFINCS measures {name: million m3} and their uptake {name: {year:
    # share}}, flooded area added per metre of sea-level rise
    volume_ref_million_m3: Optional[float] = None
    area_curve: dict = field(default_factory=dict)
    area_30cm_curve: dict = field(default_factory=dict)
    measure_storage_million_m3: dict = field(default_factory=dict)
    measure_uptake: dict = field(default_factory=dict)
    sea_area_km2_per_m: float = 0.0
    sea_area_30cm_km2_per_m: float = 0.0
    # risk-table mode (off with risk_table_csv None; replaces the event model): damage, flooded area and flood volume
    # of a domain model per climate, configuration and return period (columns climate, configuration, return_period,
    # damage_eur, area_km2, volume_million_m3). The climate moves from risk_climate_ref to risk_climate_future with
    # risk_climate_weight {year: 0-1} (risk_climate_future a climate code or a mix {code: share}, shares adding up to
    # 1, e.g. for an emission path between two modelled ones); each measure {name: configuration} of risk_measures moves the state from
    # risk_configuration_ref towards its configuration by its uptake (measure_uptake x PI). Output: expected annual
    # damage over the return periods, and damage, area and volume of risk_report_return_period
    risk_table_csv: Optional[str] = None
    risk_climate_ref: str = ""
    risk_climate_future: object = ""  # str or {str: float}
    risk_climate_weight: dict = field(default_factory=dict)
    risk_configuration_ref: str = ""
    risk_measures: dict = field(default_factory=dict)
    risk_report_return_period: int = 100


@dataclass
class CityConfig:
    name: str
    country: str
    mobility: MobilityConfig
    energy_demand: EnergyDemandConfig
    energy_supply: EnergySupplyConfig
    transport_energy: Optional[TransportEnergyConfig] = None  # None: Tallinn factors per pkm (legacy)
    microclimate: Optional[MicroclimateConfig] = None
    heat_health: Optional[HeatHealthConfig] = None
    land_use: Optional[LandUseConfig] = None  # land use sub-model (carbon sink), where a city has one
    flooding: Optional[FloodingConfig] = None  # flooding sub-model, off unless a city switches it on
    interpolation: str = "linear"  # keyframe trajectories: "linear" (Vensim lookups) or "pchip" (interpolation.py)


# ---------------------------------------------------------------------------
# TALLINN -- reference city, original Vensim calibration
# ---------------------------------------------------------------------------

# mob_inputs.csv layout (mode order: car, car passenger, public transport,
# bicycle, walk), rows = short/medium/long
_tallinn_trip_rate_internal = {
    "short":  [0.053803841, 0.010031393, 0.045166865, 0.0081743,    0.444160633],
    "medium": [0.411726934, 0.098982613, 0.337763626, 0.010761575,  0.078466005],
    "long":   [0.205819091, 0.042649515, 0.173491533, 0.000901984,  5.28652e-08],
}
_tallinn_trip_rate_od = {
    "short":  [0.001382669, 0.000267208, 0.001649848, 0.000210527,  0.008027336],
    "medium": [0.167456967, 0.036955099, 0.265295936, 0.001888521,  0.010288415],
    "long":   [1.505354624, 0.295876048, 1.40113854,  0.003374393,  6.39979e-06],
}
_tallinn_speed_internal = {
    "short":  [4.827300479, 4.996112655, 4.637179798, 12.37711409,  4.630704888],
    "medium": [13.56955874, 13.43467681, 10.1452391,  11.6817183,   4.378480368],
    "long":   [20.42536667, 20.46145732, 14.18191382, 11.54904423,  4.130219327],
}
_tallinn_speed_od = {
    "short":  [6.768238522, 6.76171463,  3.750591121, 14.12822434,  5.415632737],
    "medium": [17.3686944,  17.24267216, 6.448048122, 12.48419053,  4.884849543],
    "long":   [29.15371155, 29.0770918,  18.14241815, 11.70668359,  4.227508913],
}

# ABM light base year 2019, working day, without through traffic (D47; abm_base_year.py)
import json as _json

_TALLINN_ABM = _json.loads((Path(__file__).parent / "abm_base_year" / "tallinn.json").read_text())


def _abm_table(data: dict, key: str) -> dict:
    return {z: {c: list(v) for c, v in data[key][z].items()} for z in data[key]}


# Coping-type sensitivity for Tallinn 2050 (D44): half-way from the 2019 distribution to the
# mean of Naples and Granollers. D1.3 relates the larger shares of engaging types in southern
# countries to climate impacts already experienced; Tallinn's CDD stay far below southern levels,
# hence half-way as upper bound. Not part of the main pathway: set
# mobility.coping_type_distribution_2050 to this value for the sensitivity run.
TALLINN_COPING_2050_SENSITIVITY = (0.055, 0.1225, 0.2175, 0.23, 0.24, 0.145)

TALLINN = CityConfig(
    name="Tallinn",
    country="Estonia",
    mobility=MobilityConfig(
        population_internal=436772,
        population_od=113320,
        initial_trip_length_internal=tuple(_TALLINN_ABM["centroid_km"]["internal"][c] for c in ("short", "medium", "long")),
        initial_trip_length_od=tuple(_TALLINN_ABM["centroid_km"]["origin destination"][c] for c in ("short", "medium", "long")),
        initial_trip_rate=_abm_table(_TALLINN_ABM, "rate"),
        initial_travel_speed=_abm_table(_TALLINN_ABM, "speed_kmh"),
        trip_length_by_mode=_abm_table(_TALLINN_ABM, "length_km"),
        travel_time_by_mode=_abm_table(_TALLINN_ABM, "time_h"),
        # D3.3 Table 28 / Fig. 73, metropolitan Estonia (KNOWING survey 2023); was national Estonia (D1.3)
        # class B: VoT = 5.10 EUR/h (Granollers calibration, ES51 GDP 31,462 PPS) x (GDP/31,462)^0.9,
        # GDP elasticity 0.9 (Wardman et al. 2016; Abrantes and Wardman 2011); GDP 22,626 PPS (regsim store)
        value_of_time_base=11.37,  # D48: 3 x the D39 value, best joint fit on the ABM base year (test)
        coping_type_distribution=(0.09, 0.17, 0.32, 0.13, 0.13, 0.17),
        cooling_degree_days=8.6,  # MAED-City base year (D3.3 Table 7); was 100 (Vensim default)
        cooling_degree_days_trajectory={2019: 8.6, 2050: 15.0},  # CETS 2050 (D3.3 Table 7)
        apply_cdd_baseattr_compensation=True,  # verified: produces stable near-2019-equilibrium behavior (65.7%->66.3%->65.0% oscillation) vs. monotonic drift when off (65.7%->67.9%); see mobility.py _compute_baseattr_calibration
        policy_car_costs_fuel={2019: 0.17, 2030: 0.185, 2040: 0.195, 2050: 0.2},
        policy_car_costs_ev={2019: 0.2, 2030: 0.15, 2040: 0.13, 2050: 0.12},
        policy_capacity_adaptation={2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.75},
        policy_parking_cost_adaptation={2019: 1, 2030: 1.1, 2040: 1.2, 2050: 1.3},
        policy_area_toll={2019: 0, 2030: 10, 2040: 15, 2050: 20},
        policy_road_pricing={2019: 0, 2030: 0.1, 2040: 0.3, 2050: 0.5},
        policy_cycling_attractiveness={2019: 0, 2030: 0.5, 2040: 1.5, 2050: 2.5},
        policy_pt_traveltime_adaptation={2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.75},
        policy_distance_adaptation={2019: 0, 2030: 0.05, 2040: 0.05, 2050: 0.05},
        policy_car_passenger_attractiveness={2019: 0, 2030: 0.5, 2040: 1.5, 2050: 2.5},
        policy_ev_adoption_adaptation={2019: 1, 2030: 1.2, 2040: 1.2, 2050: 1.2},
        pop_net_increase_internal={2009: 0, 2019: 182, 2030: 243.3, 2040: 259.5},  # Vensim data, per month; replaced by _apply_abm
        pop_net_increase_od={2009: 0, 2019: 0, 2030: 0, 2040: 0},
        area_toll_applicable=True,
        # ZEV fleet share of the ABM light optimised scenario (D3.3 Table 1: 18/45/80 %), D42; 2019-2024 Estonian fleet anchors
        ev_pi_trajectory={2019: 0.03, 2022: 0.2, 2024: 1.0, 2030: 18.0, 2040: 45.0, 2050: 80.0},
        ev_bau_damping_pivot_year=2026,  # last shared historical anchor; BAU damps to ~half PI=1 by 2050
        # class R and TR Cal per intervention, fitted jointly to the ABM light pathway pkm shares
        # and single-measure effects (regsim sd_knowing.recalibrate_joint, D38; squared error pathways
        # 0.0036, effects 0.0023; logit mode choice D51, full ABM light export D50, BAU EV D59)
        mode_change_destination_weighting=True,  # D43
        initial_split_by_coping_type=True,  # D45
        attr_distinction=0.0,  # D46/D51: constant type profiles cancel in the pivot-point logit
        push_levers_by_compliance=True,  # D48
        road_pricing_od_km=8.0,  # D49: in-city part of OD car trips = mean internal car trip (ABM light)
        shorter_trips_rechoose_mode=True,  # D49: shortened trips choose their mode anew
        value_of_time_profile_scale=0.25,  # D48: +/-5 % instead of +/-20 %
        mode_change_destination_blend=0.25,  # Tallinn's bicycle share is close to 0 in the base year
        mode_choice="logit",  # D51
        logit_scale=0.2375,
        # adjustment rate bounded to 0.5 (time constant 1.44 years; author decision of 11 December 2026,
        # docs/smoothing.md): the fitted 0.6973 let the shares follow the start of the measures at once
        logit_adjustment=0.5,
        mode_change_damping=0.3400,
        attr_offset={"car passenger": -5.435, "public transport": 0.665, "bicycle": -1.646, "walk": 5.793},
        # perceived-time levers of the ABM light measure tables (D41): cycling resistance (D3.3 Table 1: core network -25/-75/-90 %, citywide -5/-15/-25 %, mean),
        # traffic calming walk/cycling bonus, 15-minute city bonus for short trips
        cycling_resistance_reduction={2019: 0.0, 2030: 0.15, 2040: 0.45, 2050: 0.575},
        traffic_calming_time_bonus={"walk": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075}, "bicycle": {2019: 0.0, 2030: 0.0125, 2040: 0.025, 2050: 0.0375}},
        fifteen_minute_time_bonus={"walk": {2019: 0.0, 2030: 0.05, 2040: 0.10, 2050: 0.15}, "bicycle": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075}},
        lever_calibration={"capacity": 0.321, "parking": 0.791, "area_toll": 0.148, "road_pricing": 0.259, "cycling": 1.951, "pt_traveltime": 0.145, "distance": 0.417, "car_passenger": 0.826},
        mode_specific_trip_length=None,  # derived empirically in mobility.py for comparison
    ),
    energy_demand=EnergyDemandConfig(
        xlsx_path=_resolve_data_path("EN_MEADCityInput.xlsx"),
        sheet_name="CETS",
        detailed_heating_breakdown=True,
    ),
    energy_supply=EnergySupplyConfig(
        xlsx_path=_resolve_data_path("Supply_Data_Tallinn.xlsx"),
        has_district_heating=True,
        dh_chp_boiler_import_heat=True,  # Peat CHP heat of the supply table (26 GWh in 2019)
        # district heat accounted as in MAED-City (D3.3: 901 kt direct CO2 in 2019): boilers by fuel input [A] and the
        # fossil part of the Iru waste CHP, calibrated to the 901 kt (379 t/GWh of heat and power output) [A]
        dh_boiler_efficiency=0.9,
        waste_fossil_ef_t_per_gwh=379.0,
        # KNOWING pathway: district heat reaches the IESopt 2050 state by 2040 (fossil-free; the CO2 per capita KPIs of
        # D3.3 Table 6 imply it); share of the way rising linearly 2019-2040, lever = share x 31 / (t - 2019) [A]
        policy_supply={"district_heating": {y: min(1.0, (y - 2019) / 21) * 31 / (y - 2019) if y > 2019 else 31 / 21
                                            for y in range(2019, 2051)}},
        # Evidence-based trajectory (kg CO2/kWh), anchored to actual reported
        # values rather than an EU-average assumption:
        #   2019: ~0.78 (oil-shale-dominated, validated against earlier
        #         Estonian Competition Authority / Elering cross-check)
        #   2024: ~0.42 (Ember/Nowtricity reported actual, 52% renewable share)
        #   2030: ~0.20 (continued wind/solar buildout per NECP, before oil
        #         shale phase-out begins)
        #   2050: ~0.02 (Estonia NECP 2025 targets -95% GHG vs. 1990 by 2050;
        #         oil shale phase-out starts 2040 per SEI/Balmorel modelling)
        # NOTE: these are still desk-research anchors, not a primary national
        # projection (e.g. Elering's own long-term scenario). Flagging for
        # Martin to confirm/replace with an official Estonian source if one
        # exists, the same way the Spanish REE/PNIEC/PROENCAT path was used
        # for Granollers.
        #
        # EXPLICIT DECISION: the original Submodel_EnergySupply_v4.mdl
        # contains its own simplified built-in assumption for Estonia
        # ("Average for Estonia: 0.4, going linear towards zero until
        # 2050" -- ES ImportedElectricityMixFactor = 0.4 - 0.4/31*(Time-
        # 2019)). This evidence-based trajectory (0.78->0.02) REPLACES
        # that simplified in-model assumption, the same way Granollers
        # replaced the Vensim model's generic EU-average default with a
        # Spain-specific REE/PNIEC/PROENCAT path.
        grid_emission_factor={2019: 0.78, 2024: 0.42, 2030: 0.20, 2050: 0.02},
        plater_pv_target_2050=None,
        fuel_ef_transport_t_per_gwh=258.0,  # weighted over the fuels of D3.3 Table 3
        fuel_ef_other_t_per_gwh=211.0,
    ),
    # demonstrator runs keep the pathway-design coupling of D2.4 Table 14 (D60)
    microclimate=MicroclimateConfig(
        calibration_csv=_resolve_data_path("mc4_cal_tallinn.csv"), city_area_km2=159.2, coupling="traffic_calming",
        # lambda of the published Vensim calibration (mc1.cin, Zenodo 10.5281/zenodo.18420255; features: sealed area,
        # buildings, young trees, mature trees): the signs of D2.4 Figure 28 and D3.3 5.5.7 (sealed area and buildings
        # warm, trees cool), the shift per class reproduces the 2019 levels; decided by Martin Zach on 17 December
        # 2026 against the joint Python fit (paper Task F, scripts/microclimate_fit_tallinn.py) [T]
        lam={"tmax": [0.0137943, 0.0184623, -0.00140281, -0.0448671],
             "tmin": [0.0202739, 0.0179959, -0.00368548, -0.00451301]},
        # feature effects scaled to the PALM-4U scenario rasters (Zenodo 10.5281/zenodo.25017130 with the corrected
        # Tmax 2040) within the city boundary (GISCO LAU 2021; the area of the class table: 2019 levels Tmax 29.65,
        # Tmin 21.18 against 29.66, 21.14 °C), 2030/2040/2050 against the reference, same forcing: Tmax
        # -0.09/-0.10/-0.18 K, Tmin -0.06/-0.11/-0.18 K; least squares over the three years, residual up to 0.054 K
        # (Tmin 2030; PALM's 2030 cooling is in part run-to-run variability); CDD of the full pathway unchanged
        # (beta cross-calibrated after the scaling; scripts/microclimate_fit_tallinn.py) [T]
        output_scale={"tmax": 1.982, "tmin": 0.882},
        # the new buildings of the PALM-4U scenarios happen in BAU as well (urban development, not a measure) [A]
        development_in_reference=True,
    ),
    # Estonian fleet 0.749 kWh/vkm (energy_demand.TallinnConversionFactors); load factor 1.23 (D3.3 MAED-City key measures)
    transport_energy=TransportEnergyConfig(car_fossil_kwh_per_vkm=0.749, car_electric_kwh_per_vkm=0.222, load_factor=1.23, od_energy_share=0.5),
)


# ---------------------------------------------------------------------------
# GRANOLLERS -- v8 (PLATER PV correction), migrated from the standalone
# granollers_integrated_model.py script into this generic CityConfig
# structure. All values below are transcribed VERBATIM from that script's
# hardcoded NumPy arrays/scalars (mobility) and from EN_MEADCityInput_
# 0527_v6.xlsx (energy demand) -- not re-derived or approximated.
#
# Mode order in the original script: car, car passenger, public transport,
# bicycle, walk (NM=5) -- matches MODES exactly.
# Zone order: internal, origin destination (NZ=2) -- matches TRAFFIC_TYPES.
# Coping-type order matches COPING_TYPES.
# ---------------------------------------------------------------------------

# TR_InitialTripRate[zone, trip_length, mode] -- trips/person/day
_granollers_trip_rate_internal = {
    "short":  [0.045505, 0.010921, 0.018202, 0.036404, 1.392465],
    "medium": [0.227527, 0.047326, 0.050056, 0.050056, 0.139246],
    "long":   [0.182022, 0.032764, 0.022753, 0.004551, 0.015472],
}
_granollers_trip_rate_od = {
    "short":  [0.006127, 0.000943, 0.007777, 0.007070, 0.150830],
    "medium": [0.300245, 0.046192, 0.147766, 0.015319, 0.035822],
    "long":   [0.306372, 0.047134, 0.103695, 0.001178, 0.001885],
}
# TR_InitialTravelSpeed[zone, trip_length, mode] -- km/h
_granollers_speed_internal = {
    "short":  [8.0, 8.0, 3.5, 12.0, 4.5],
    "medium": [18.0, 18.0, 8.0, 11.5, 4.3],
    "long":   [28.0, 28.0, 12.0, 11.0, 4.1],
}
_granollers_speed_od = {
    "short":  [10.0, 10.0, 5.0, 13.0, 5.0],
    "medium": [30.0, 30.0, 15.0, 12.0, 4.8],
    "long":   [55.0, 55.0, 40.0, 11.5, 4.2],
}

GRANOLLERS = CityConfig(
    name="Granollers",
    country="Spain (Catalonia)",
    mobility=MobilityConfig(
        population_internal=60108,   # XLSX row 35, 2019 anchor (HBP[0])
        population_od=45000,         # HBP[1] -- script hardcoded, not from row 35
        initial_trip_length_internal=(0.90, 3.50, 10.00),
        initial_trip_length_od=(1.20, 6.00, 20.00),
        initial_trip_rate={"internal": _granollers_trip_rate_internal, "origin destination": _granollers_trip_rate_od},
        initial_travel_speed={"internal": _granollers_speed_internal, "origin destination": _granollers_speed_od},
        # D3.4b section 5.3.3, urban Spain (KNOWING survey 2023); was national Spain (D1.3)
        coping_type_distribution=(0.03, 0.09, 0.09, 0.37, 0.33, 0.10),
        cooling_degree_days=380,  # Mediterranean climate (PVGIS/Catalan climate data)
        apply_cdd_baseattr_compensation=False,  # Granollers' own TR_BaseAttr is already hand-tuned; this correction is NOT needed (and was found to double-correct PT's GC by +2.49 when mistakenly left on)
        # Mode-specific empirical trip lengths (the v8 "PKM fix") --
        # TR_TripLength[zone, mode], km. This is the PRIMARY method for
        # Granollers (unlike Tallinn, no centroid/mode-specific ambiguity
        # was left open -- this was already the resolved v8 approach).
        mode_specific_trip_length={
            "internal": {"car": 3.8, "car passenger": 3.5, "public transport": 2.8, "bicycle": 2.0, "walk": 0.9},
            "origin destination": {"car": 18.0, "car passenger": 18.0, "public transport": 18.0, "bicycle": 5.0, "walk": 1.5},
        },
        # Policy time series. NOTE: the original script's PI=1 run applies
        # every lever via a SHARED ramp curve RP=[2019:0, 2030:.5, 2040:.75,
        # 2050:1] multiplying each policy's own adaptation series below --
        # captured here as PI_dict-equivalent policy series already at
        # PI=1 strength (PI multiplier itself is handled in mobility.py via
        # self.pi, consistent with the Tallinn translation).
        policy_car_costs_fuel={},  # not a time series for Granollers -- see car_cost_per_km_fuel_constant
        policy_car_costs_ev={},
        policy_capacity_adaptation={2009: 1, 2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.85},  # CAS
        policy_parking_cost_adaptation={2009: 1, 2019: 1, 2030: 1.1, 2040: 1.2, 2050: 1.2},  # PAS
        policy_area_toll={},  # ARS = np.zeros(NT) -- area toll not applicable (city too small)
        policy_road_pricing={2009: 0, 2019: 0, 2030: 0.0, 2040: 0.30, 2050: 0.30},  # pathway figure: introduced after 2030, 0.30 EUR/km by 2040 [L]
        policy_cycling_attractiveness={2009: 0, 2019: 0, 2030: 1.0, 2040: 1.5, 2050: 1.5},  # pathway figure: 66 % of the SUMP cycling measures by 2030, 100 % by 2040 [L]
        policy_pt_traveltime_adaptation={2009: 1, 2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.85},  # PTS
        policy_distance_adaptation={},
        policy_car_passenger_attractiveness={},  # not a measure of the pathway figure (v8: 0.5 / 1.5 / 1.5)
        policy_ev_adoption_adaptation={},  # EV trajectory handled separately (ev_pi_trajectory below)
        policy_street_green={2019: 0.0, 2030: 0.5, 2040: 0.75, 2050: 1.0},  # = RP itself when active
        pop_net_increase_internal={},  # Granollers uses a growing-population RATE (POP_GROWTH_ARR
        pop_net_increase_od={},        # derived from XLSX row 35), not a net-increase series --
                                        # see note below; population growth is handled via the
                                        # shared POP_GROWING interpolation, not this field, for Granollers.
        area_toll_applicable=False,    # city too small, no cordon infrastructure
        ev_pi_trajectory={2019: 0.2, 2022: 1.5, 2025: 7.0, 2028: 14.0, 2030: 20.0, 2040: 55.0, 2050: 80.0},  # EV_PI, percent
        # --- Generalised-cost formula parameters (Granollers-specific) ---
        base_attr_by_mode_and_zone={
            "car": (2.0399, 3.2007),
            "car passenger": (1.7911, 2.9519),
            "public transport": (2.6624, 3.7156),
            "bicycle": (4.4269, 7.4929),
            "walk": (5.8769, 14.0183),
        },
        attr_distinction=0.22142,
        value_of_time_base=5.09502,
        value_of_time_dist=0.1,
        value_of_time_profile=(3.0, -2.0, 2.0, -3.0, -1.0, 1.0),
        network_capacity=440000.0,
        pt_cost_by_zone=(0.0, 0.72),
        car_cost_per_km_fuel_constant=0.10,
        car_cost_per_km_ev_constant=0.04,
        parking_cost_base=0.18,
        access_time_by_mode={
            "car": (0.15, 0.15),
            "car passenger": (0.10, 0.10),
            "public transport": (0.20, 0.20),
            "bicycle": (0.0, 0.0),
            "walk": (0.0, 0.0),
        },
        # class R, fitted to the previous model trajectories (legacy -CDD attractiveness terms)
        # (regsim sd_knowing.recalibrate_class_r, decisions D32/D35; squared error 0.0000)
        mode_change_damping=0.8400,
        attr_offset={"car passenger": -0.000, "public transport": -1.900, "bicycle": -3.800, "walk": -3.800},
    ),
    energy_demand=EnergyDemandConfig(
        xlsx_path=_resolve_data_path("EN_MEADCityInput_0527_v6.xlsx"),
        sheet_name="CETS",
        detailed_heating_breakdown=True,
    ),
    energy_supply=EnergySupplyConfig(
        xlsx_path=None,  # no multi-technology capacity XLSX -- synthetic data used instead
        has_district_heating=False,  # no DH network at all (em_dh = 0 always)
        # Spain PNIEC trajectory: 0.190 (2019 actual) -> 0.060 (2030,
        # PNIEC milestone) -> 0.005 (2050, near-zero residual for gas
        # peakers/balancing). Replaces the .mdl's generic EU-average
        # default, the same way Tallinn's evidence-based path replaced
        # the .mdl's simplified Estonia assumption.
        grid_emission_factor={2019: 0.190, 2030: 0.060, 2050: 0.005},
        # PLATER (Catalonia territorial renewable energy plan, pending
        # approval ~2027): 79.9 MWp by 2050 (7.7 non-urbanised land +
        # 4.4 infrastructure + 67.8 buildings). Supersedes the earlier
        # 250 MWp "ambitious technical potential" assumption.
        plater_pv_target_2050=79.9,
        fossil_power_dispatch_mode="fixed_schedule",
        fossil_power_decay_per_year=0.0,  # not used in fixed_schedule mode, kept 0 for clarity
        fossil_power_emission_factor=0.45,  # kt CO2/GWh = kg/kWh, Gas-CHP-specific (vs Tallinn's blended 0.55)
        synthetic_supply_data=lambda: {
            "ES ElectricityCapacity": {
                "PV": (2.0, 79.9),
                "Natural Gas CHP el": (15.0, 2.0),
            },
            "ES ElectrictitySupply": {
                # PV: capacity x PV_YIELD(1.5) -- supply_2019/capacity_2019 ratio = 1.5,
                # reproduced here via matching 2019 numbers so the existing
                # capacity_scaled() logic in energy_supply.py yields the
                # same productivity ratio.
                "PV": (2.0 * 1.5, 79.9 * 1.5),
                # Gas CHP: PP_CHP = IC_GasCHP * 2.0 -- same trick, ratio = 2.0
                "Natural Gas CHP el": (15.0 * 2.0, 2.0 * 2.0),
            },
            "ES HeatCapacity": {},  # no DH network
            "ES HeatSupply": {},
        },
    ),
)


# ---------------------------------------------------------------------------
# NAPLES -- Mediterranean large-city case, populated from public sources.
#
# DATA SOURCES (per field):
#   Population     : ISTAT 2019 permanent census (comune.napoli.it / istat.it)
#   Mode shares    : ISFORT Audimob 2019 national report + Naples-context
#                    adjustment (Naples PUMS PDFs not machine-readable;
#                    car share lowered vs. national 62.5% due to Naples'
#                    dense urban fabric and metro/funicular network;
#                    PT raised accordingly). FLAG for replacement once the
#                    Comune di Napoli PUMS 2021 technical annex is accessible.
#   Trip rates     : Derived from ISFORT 2019 (1.76 trips/cap/day Italy
#                    national) distributed across modes using estimated
#                    mode shares, then split by zone/length following the
#                    same structural logic as Granollers.
#   Travel speeds  : Naples-specific estimates; car speeds reflect severe
#                    urban congestion (TomTom Traffic Index 2019: Naples
#                    ranked among Italy's most congested cities, ~50-55%
#                    congestion level); PT speeds reflect mixed bus/metro
#                    network.
#   EV trajectory  : EAFO 2019 fleet share (0.3% BEV); 2030 PNIEC 2023
#                    Policy Driven scenario (6.6M BEV+PHEV / ~40M fleet =
#                    16.5%); 2050 extrapolated to 85% (EU full-fleet target
#                    trajectory, consistent with Italian PNIEC decarbonisation
#                    goal). BAU uses same damping structure as Tallinn
#                    (pivot 2026).
#   Grid EF        : Nowtricity/Terna 2019 actual (0.362 kg/kWh); PNIEC 2023
#                    2030 milestone (~0.150 kg/kWh, 65% renewable target);
#                    2050 near-zero (0.010 kg/kWh, full decarbonisation).
#   PV capacity    : GSE 2019 report: Campania total 751 MWp. Naples city
#                    share estimated by population ratio (905k / 5.7M ×
#                    751) ≈ 119 MWp, corrected downward (~40%) for urban
#                    density vs. rural Campania → 70 MWp 2019 baseline.
#                    2050 target: Campania 2030 target 873 MWp (Clean
#                    Cities / ScienceDirect 2050 study), Naples urban share
#                    ~130 MWp.
#   Coping types   : PLACEHOLDER -- must be replaced with KNOWING Naples
#                    survey data. Using Mediterranean profile similar to
#                    Granollers as best available proxy.
#   Energy demand  : PLACEHOLDER xlsx_path -- a Naples-specific MAED-City
#                    XLSX does not yet exist. Energy demand submodel cannot
#                    run until this file is provided by KNOWING partners.
#   Policy levers  : Adapted from Naples PUMS 2021 strategy documents
#                    (Clean Cities summary + ambientenonsolo.com coverage):
#                    ZTL expansion (area toll: YES, city already has ZTL),
#                    PT travel-time targets (-25% by 2030), cycling
#                    infrastructure programme (12 new routes planned),
#                    parking cost increases. Magnitudes calibrated to be
#                    consistent with Granollers / Tallinn PI=1 ranges.
# ---------------------------------------------------------------------------

_naples_trip_rate_internal = {
    "short":  [0.15459, 0.05274, 0.15526, 0.0448, 0.11069],
    "medium":  [0.20748, 0.0643, 0.18104, 0.00712, 0.00148],
    "long":  [0.03302, 0.00812, 0.02052, 0.0, 0.0],
}
_naples_trip_rate_od = {
    "short":  [0.05794, 0.0199, 0.06242, 0.0185, 0.08998],
    "medium":  [0.15837, 0.0526, 0.15798, 0.02769, 0.02216],
    "long":  [0.17878, 0.05266, 0.13642, 0.00574, 3e-05],
}

# TR_InitialTravelSpeed[zone, trip_length, mode] -- km/h
# Naples urban speeds: severe congestion (TomTom 2019: ~50-55% congestion)
_naples_speed_internal = {
    "short":  [10.0, 10.0,  8.0, 12.0, 4.5],
    "medium": [14.0, 14.0, 12.0, 11.5, 4.3],
    "long":   [18.0, 18.0, 16.0, 10.5, 4.1],
}
_naples_speed_od = {
    "short":  [14.0, 14.0, 12.0, 13.0, 4.5],
    "medium": [25.0, 25.0, 18.0, 12.0, 4.3],
    "long":   [45.0, 45.0, 35.0, 11.0, 4.2],
}

NAPLES = CityConfig(
    name="Naples",
    country="Italy (Campania)",
    mobility=MobilityConfig(
        # ISTAT 2019 permanent census: Naples comune ~905,000; metropolitan
        # commuter inflow estimated at ~250,000 (hinterland to city-proper flows
        # not yet available from ISTAT OD microdata -- FLAG for update).
        population_internal=954_318,  # D3.4a Table A-15 (MAED-City); was 905,000 (ISTAT)
        population_od=2_050_000,  # derived: Citta metropolitana di Napoli (about 3.0 M) minus the city (D34)
        # Centroid distances: Naples is denser than Granollers; shorter trip
        # lengths consistent with compact Mediterranean city fabric.
        # class centroids and trip rates from ABM light base year (D3.4a Fig. A-87/A-88; estimate_trip_classes.py)
        initial_trip_length_internal=(1.19, 6.96, 20.71),
        initial_trip_length_od=(1.33, 8.06, 32.29),  # OD trips longer by the Tallinn ratio per mode
        initial_trip_rate={
            "internal": _naples_trip_rate_internal,
            "origin destination": _naples_trip_rate_od,
        },
        initial_travel_speed={
            "internal": _naples_speed_internal,
            "origin destination": _naples_speed_od,
        },
        # Mode-specific empirical trip lengths (estimated; FLAG for replacement
        # with survey-derived values from KNOWING data or PUMS technical annex).
        mode_specific_trip_length={
            "internal": {
                "car": 4.2, "car passenger": 4.0,
                "public transport": 3.5, "bicycle": 2.2, "walk": 0.8,
            },
            "origin destination": {
                "car": 16.0, "car passenger": 16.0,
                "public transport": 15.0, "bicycle": 4.5, "walk": 1.2,
            },
        },
        # D3.4a Fig. A-94, metropolitan Italy (KNOWING survey 2023). Table A-29
        # of D3.4a lists the same values in reverse order of types.
        coping_type_distribution=(0.01, 0.06, 0.14, 0.29, 0.37, 0.14),
        # Naples: Mediterranean climate, ~120 CDD (higher than Tallinn,
        # lower than Granollers' 380; PVGIS data for Campania).
        cooling_degree_days=326,  # MAED-City base year (D3.4a heat-wave table); was 120 (PVGIS estimate)
        cooling_degree_days_trajectory={2019: 326.0, 2050: 610.0},  # CETS 2050
        apply_cdd_baseattr_compensation=False,  # BaseAttr hand-tuned below; same logic as Granollers
        # Base attractiveness by mode and zone: calibrated so 2019 logit
        # equilibrium reproduces estimated Naples mode split (car ~50%,
        # PT ~25%, walk ~22%, bicycle ~2%, car_pass ~15% rough target).
        # Values are provisional estimates; recalibrate once real mode-share
        # data from PUMS or KNOWING survey is available.
        base_attr_by_mode_and_zone={
            "car":              (2.10, 3.30),
            "car passenger":    (1.80, 3.00),
            "public transport": (2.90, 3.90),   # higher than Granollers: metro/funicular network
            "bicycle":          (3.80, 6.50),   # lower than Granollers: hillier terrain, less cycle culture
            "walk":             (5.50, 12.00),
        },
        # Generalised-cost formula: Southern Italian city, similar VoT to
        # Granollers; attr_distinction estimated, needs KNOWING survey data.
        attr_distinction=0.22,
        # class B: VoT = 5.10 EUR/h (Granollers calibration, ES51 GDP 31,462 PPS) x (GDP/31,462)^0.9,
        # GDP elasticity 0.9 (Wardman et al. 2016; Abrantes and Wardman 2011); GDP 19,000 PPS (regsim store)
        value_of_time_base=3.24,
        value_of_time_dist=0.1,
        value_of_time_profile=(3.0, -2.0, 2.0, -3.0, -1.0, 1.0),
        # Naples road network: estimated ~3.5M car trips/day capacity
        # (vs. Granollers 440k for 105k pop; Naples is ~15x larger).
        network_capacity=3_500_000.0,
        pt_cost_by_zone=(0.0, 1.10),  # Naples ANM/EAV flat fare ~1.10 EUR (2019)
        car_cost_per_km_fuel_constant=0.12,   # Italy avg fuel cost/km 2019 (ACI data)
        car_cost_per_km_ev_constant=0.05,
        parking_cost_base=1.0,   # EUR/trip; Naples urban parking ~0.5-2 EUR/h
        access_time_by_mode={
            "car":              (0.15, 0.15),
            "car passenger":    (0.10, 0.10),
            "public transport": (0.25, 0.25),   # longer PT access: infrequent buses, station distance
            "bicycle":          (0.0,  0.0),
            "walk":             (0.0,  0.0),
        },
        # Policy levers (PI=1 strength), based on Naples PUMS 2021 strategy:
        policy_car_costs_fuel={},   # constant (car_cost_per_km_fuel_constant used instead)
        policy_car_costs_ev={},
        # Policy paths from D3.4a Table A-27 (ABM light optimised scenario), mapped
        # like Tallinn's Table 1 (D3.3): capacity -5/-15/-25 %, parking +10/+20/+30 %,
        # central zone charge 10/15/20 EUR/entry, road pricing 0.10/0.30/0.50 EUR/km (city).
        policy_capacity_adaptation={2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.75},
        policy_parking_cost_adaptation={2019: 1, 2030: 1.1, 2040: 1.2, 2050: 1.3},
        policy_area_toll={2019: 0, 2030: 10, 2040: 15, 2050: 20},
        policy_road_pricing={2019: 0, 2030: 0.10, 2040: 0.30, 2050: 0.50},
        policy_cycling_attractiveness={2019: 0, 2030: 0.4, 2040: 1.2, 2050: 2.0},  # 12 new routes PUMS target
        # PT: Table A-27 gives -15 % (2040) and -25 % (2050); 2030 is "metro extensions",
        # not quantified, so the previous 0.90 is kept. Cycling (citywide -5/-15/-25 %,
        # no core-network measure as in Tallinn) keeps its previous series.
        policy_pt_traveltime_adaptation={2019: 1, 2030: 0.90, 2040: 0.85, 2050: 0.75},
        policy_distance_adaptation={2019: 0, 2030: 0.05, 2040: 0.05, 2050: 0.05},  # 15-minute city as Tallinn
        policy_car_passenger_attractiveness={2019: 0, 2030: 0.5, 2040: 1.5, 2050: 2.5},  # car occupancy -5/-15/-25 %
        policy_ev_adoption_adaptation={},
        policy_street_green={},     # not a Naples PUMS lever
        pop_net_increase_internal={},  # ISTAT projects Campania slight population decline; using zero
        pop_net_increase_od={},
        area_toll_applicable=True,  # Naples ZTL already in place; model its expansion
        # EV trajectory (PI=1): EAFO 2019 baseline + PNIEC 2023 Policy Driven
        # 2030 target (6.6M / ~40M Italian fleet = 16.5%) + EU 2050 trajectory.
        ev_pi_trajectory={
            2019: 0.3, 2022: 1.0, 2025: 4.0,
            2030: 18.0, 2040: 51.0, 2050: 85.0,  # ZEV share, D3.4a Table A-27
        },
        ev_bau_damping_pivot_year=2026,  # same structure as Tallinn; BAU ~half PI=1 from 2026
        # class R and TR Cal per intervention, fitted jointly to the ABM light pathway pkm shares
        # and single-measure effects (regsim sd_knowing.recalibrate_joint, D38; squared error pathways
        # 0.0005, effects 0.0007)
        mode_change_destination_weighting=True,  # D43
        initial_split_by_coping_type=True,  # D45
        mode_change_damping=0.2092,
        attr_offset={"car passenger": 0.080, "public transport": -3.147, "bicycle": -7.907, "walk": -15.000},
        # perceived-time levers of the ABM light measure tables (D41): cycling resistance (D3.4a Table A-27: citywide -5/-15/-25 %),
        # traffic calming walk/cycling bonus, 15-minute city bonus for short trips
        cycling_resistance_reduction={2019: 0.0, 2030: 0.05, 2040: 0.15, 2050: 0.25},
        traffic_calming_time_bonus={"walk": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075}, "bicycle": {2019: 0.0, 2030: 0.0125, 2040: 0.025, 2050: 0.0375}},
        fifteen_minute_time_bonus={"walk": {2019: 0.0, 2030: 0.05, 2040: 0.10, 2050: 0.15}, "bicycle": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075}},
        lever_calibration={"capacity": 1.653, "parking": 1.890, "area_toll": 0.063, "road_pricing": 0.458, "cycling": 9.917, "pt_traveltime": 7.565, "distance": 15.365, "car_passenger": 1.639},
    ),
    energy_demand=EnergyDemandConfig(
        # reconstructed from D3.4a (build_naples_d34a_xlsx.py); replaces the estimate of build_naples_xlsx.py
        xlsx_path=_resolve_data_path("EN_MEADCityInput_Naples_D34a.xlsx"),
        sheet_name="CETS",
        detailed_heating_breakdown=False,
    ),
    energy_supply=EnergySupplyConfig(
        xlsx_path=_resolve_data_path("Supply_Data_Naples.xlsx"),  # IESopt Tables A-19, A-24, A-25 (D3.4a)
        has_district_heating=True,  # DH from 2030 in the CETS (geothermal, heat pumps)
        # Italy grid EF trajectory:
        #   2019: 0.362 kg/kWh (Nowtricity/Terna actual)
        #   2030: 0.150 kg/kWh (PNIEC 2023 target: 65% renewable in electricity)
        #   2050: 0.010 kg/kWh (PNIEC full decarbonisation goal)
        grid_emission_factor={2019: 0.362, 2030: 0.150, 2050: 0.010},
        plater_pv_target_2050=899.0,  # A24
        fossil_power_dispatch_mode="fixed_schedule",
        fossil_power_decay_per_year=0.0,
        fossil_power_emission_factor=0.45,
        fuel_ef_transport_t_per_gwh=254.0,  # weighted over the fuels of D3.4a Table A-13
        fuel_ef_other_t_per_gwh=205.0,
    ),

    # Italian fleet about 7 l/100 km (0.65 kWh/vkm), EV 0.17 kWh/vkm (estimates); load factor 1.11 (D3.4a Table A-15)
    transport_energy=TransportEnergyConfig(car_fossil_kwh_per_vkm=0.65, car_electric_kwh_per_vkm=0.17, load_factor=1.11, od_energy_share=0.5,
        # biofuel share of non-electric transport fuels: A-13 (3.1 % in 2019); 2030-2050 from Fig. A-60
        # (biofuel against fossil motor fuels: 2 %/33 %, 4 %/23 %, 5 %/18 %, 6 %/13 % of final energy)
        non_fossil_fuel_share={2019: 0.031, 2030: 0.057, 2040: 0.15, 2045: 0.22, 2050: 0.32}),
)


# ---------------------------------------------------------------------------
# SOUTH WESTPHALIA -- regional demonstrator (Soil fertility & agriculture),
# populated from KNOWING Deliverable D3.5. PROVISIONAL: built for
# calibration; class-R parameters (base attractiveness, damping) and the
# length-class structure of trips are to be recalibrated to the ABM light
# base year (configs/sd_calibration_targets.csv in the regsim repository).
#
# DATA SOURCES (per field):
#   Population     : D3.5 Table 11 (1,381,751 in 2019; 1,264,822 in 2050).
#                    The OD-zone population is not published; 437,000 is a
#                    placeholder giving the OD zone the same per-capita trip
#                    rate as residents (24 % of trips assumed OD).
#   Trip rates     : ABM light base year (D3.5 Fig. 47/48), split into length
#                    classes (<3, 3-15, >15 km) assuming exponential trip-length
#                    distributions with the ABM mean per mode
#                    (estimate_trip_classes.py).
#   Speeds         : Granollers values (regional structure), provisional.
#   Coping types   : D3.5 Fig. 56, rural Germany (Table 25 lists the same
#                    values in reverse order).
#   CDD            : D3.5 Table 13 (MAED-City base year).
#   Costs          : fuel ~0.10 EUR/km (7 l/100 km x 1.40 EUR/l, 2019);
#                    parking base from Table 23 (0.5-2.5 EUR/h); PT fare and
#                    value of time are placeholders.
#   Policy levers  : D3.5 Table 23 (ABM light optimised scenario), mapped
#                    like Tallinn's Table 1. No area toll in SWF.
#   EV trajectory  : ZEV share 0.2 % (2019, Table 11), 19/64/91 % (Table 23).
#   Energy demand  : EN_MEADCityInput_SouthWestphalia.xlsx, reconstructed
#                    from D3.5 (build_southwestphalia_xlsx.py).
#   Energy supply  : Supply_Data_SouthWestphalia.xlsx, IESopt Tables 15-22.
#   Grid EF        : Germany 2019 about 0.40 kg/kWh (UBA); 2030 0.15 and
#                    2050 0.01 assumed in line with 80 % RE by 2030 and
#                    climate neutrality by 2045 -- not from D3.5.
# ---------------------------------------------------------------------------

_swf_trip_rate_internal = {
    "short":  [0.25714, 0.06125, 0.09688, 0.09949, 0.38948],
    "medium":  [0.65896, 0.14507, 0.21957, 0.12262, 0.00323],
    "long":  [0.59315, 0.10153, 0.13472, 0.01589, 0.0],
}
_swf_trip_rate_od = {
    "short":  [0.08743, 0.02087, 0.03527, 0.02692, 0.32768],
    "medium":  [0.30192, 0.07027, 0.11557, 0.08049, 0.06497],
    "long":  [1.11989, 0.21671, 0.30033, 0.1306, 5e-05],
}

SOUTH_WESTPHALIA = CityConfig(
    name="South Westphalia",
    country="Germany (North Rhine-Westphalia)",
    mobility=MobilityConfig(
        population_internal=1_381_751,
        population_od=551_000,  # replaced by the ABM light value x od_population_scale (_apply_abm below)
        # class centroids from ABM light mean trip lengths (estimate_trip_classes.py)
        initial_trip_length_internal=(1.07, 8.05, 29.98),
        initial_trip_length_od=(1.21, 8.29, 60.2),  # OD trips longer by the Tallinn ratio per mode
        initial_trip_rate={"internal": _swf_trip_rate_internal, "origin destination": _swf_trip_rate_od},
        initial_travel_speed={"internal": _granollers_speed_internal, "origin destination": _granollers_speed_od},
        coping_type_distribution=(0.12, 0.21, 0.27, 0.12, 0.14, 0.15),
        cooling_degree_days=21,
        cooling_degree_days_trajectory={2019: 21.0, 2050: 37.0},  # D3.5 Table 13 (CETS 2050)
        apply_cdd_baseattr_compensation=False,
        base_attr_by_mode_and_zone={  # start values from Granollers; class R, to be recalibrated
            "car":              (2.04, 3.30),
            "car passenger":    (1.80, 3.00),
            "public transport": (2.66, 3.90),
            "bicycle":          (4.00, 6.50),
            "walk":             (5.88, 12.00),
        },
        attr_distinction=0.22,
        # class B: VoT = 5.10 EUR/h (Granollers calibration, ES51 GDP 31,462 PPS) x (GDP/31,462)^0.9,
        # GDP elasticity 0.9 (Wardman et al. 2016; Abrantes and Wardman 2011); GDP 31,558 PPS (regsim store)
        value_of_time_base=5.11,
        value_of_time_dist=0.1,
        value_of_time_profile=(3.0, -2.0, 2.0, -3.0, -1.0, 1.0),
        network_capacity=None,
        pt_cost_by_zone=(2.0, 3.5),  # placeholder
        car_cost_per_km_fuel_constant=0.10,
        car_cost_per_km_ev_constant=0.05,
        parking_cost_base=1.5,
        policy_car_costs_fuel={},
        policy_car_costs_ev={},
        policy_capacity_adaptation={2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.75},
        policy_parking_cost_adaptation={2019: 1, 2030: 1.1, 2040: 1.2, 2050: 1.3},
        policy_area_toll={},
        policy_road_pricing={2019: 0, 2030: 0.05, 2040: 0.15, 2050: 0.25},
        policy_cycling_attractiveness={2019: 0, 2030: 0.5, 2040: 1.5, 2050: 2.5},
        policy_pt_traveltime_adaptation={2019: 1, 2030: 0.95, 2040: 0.85, 2050: 0.75},
        policy_distance_adaptation={2019: 0, 2030: 0.05, 2040: 0.05, 2050: 0.05},
        policy_car_passenger_attractiveness={2019: 0, 2030: 0.5, 2040: 1.5, 2050: 2.5},
        policy_ev_adoption_adaptation={},
        policy_street_green={},
        pop_net_increase_internal={},
        pop_net_increase_od={},
        area_toll_applicable=False,
        ev_pi_trajectory={2019: 0.2, 2030: 19.0, 2040: 64.0, 2050: 91.0},
        ev_bau_damping_pivot_year=2026,
        # class R and TR Cal per intervention, fitted jointly to the ABM light pathway pkm shares
        # and single-measure effects (regsim sd_knowing.recalibrate_joint, D38; squared error pathways
        # 0.0078, effects 0.0009)
        mode_change_destination_weighting=True,  # D43
        initial_split_by_coping_type=True,  # D45
        mode_change_damping=0.2682,
        attr_offset={"car passenger": 0.405, "public transport": 0.069, "bicycle": -6.544, "walk": -15.000},
        # perceived-time levers of the ABM light measure tables (D41): cycling resistance (D3.5 Table 23: network -25/-75/-90 %, local -5/-15/-25 %, mean),
        # traffic calming walk/cycling bonus, 15-minute city bonus for short trips
        cycling_resistance_reduction={2019: 0.0, 2030: 0.15, 2040: 0.45, 2050: 0.575},
        traffic_calming_time_bonus={"walk": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075}, "bicycle": {2019: 0.0, 2030: 0.0125, 2040: 0.025, 2050: 0.0375}},
        fifteen_minute_time_bonus={"walk": {2019: 0.0, 2030: 0.05, 2040: 0.10, 2050: 0.15}, "bicycle": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075}},
        lever_calibration={"capacity": 0.257, "parking": 1.527, "road_pricing": 0.772, "cycling": 0.614, "pt_traveltime": 12.002, "distance": 30.687, "car_passenger": 0.461},
    ),
    energy_demand=EnergyDemandConfig(
        xlsx_path=_resolve_data_path("EN_MEADCityInput_SouthWestphalia.xlsx"),
        sheet_name="CETS",
        detailed_heating_breakdown=True,
    ),
    energy_supply=EnergySupplyConfig(
        xlsx_path=_resolve_data_path("Supply_Data_SouthWestphalia.xlsx"),
        has_district_heating=True,
        dh_chp_boiler_import_heat=True,  # Natural Gas CHP and Peat CHP heat of the supply table (82 GWh in 2019)
        grid_emission_factor={2019: 0.40, 2030: 0.15, 2050: 0.01},
        plater_pv_target_2050=7003.0,
        fossil_power_dispatch_mode="demand_filling",
        fossil_power_decay_per_year=0.1,
        fossil_power_emission_factor=0.55,
        fuel_ef_transport_t_per_gwh=256.0,  # weighted over the fuels of D3.5 Table 9
        fuel_ef_other_t_per_gwh=241.0,
        # fossil part of the waste CHP not counted (decision of Martin Zach, 9 December 2026); with the Tallinn factor
        # (379 t/GWh) it would add about 244 kt in 2050
        waste_fossil_ef_t_per_gwh=0.0,
    ),
    # German fleet about 7.4 l/100 km (0.69 kWh/vkm), EV 0.19 kWh/vkm (estimates); load factor 1.13 (D3.5 Table 11)
    transport_energy=TransportEnergyConfig(car_fossil_kwh_per_vkm=0.69, car_electric_kwh_per_vkm=0.19, load_factor=1.13, od_energy_share=0.5,
        # biofuel and H2 share of non-electric transport fuels: T9 (4.2 % in 2019); 2030-2050 from Fig. 22
        # (fossil motor fuels 29/14/7/3 % of final energy) and T18 (H2 mobility 217 GWh in 2050)
        non_fossil_fuel_share={2019: 0.042, 2030: 0.05, 2040: 0.10, 2045: 0.26, 2050: 0.30}),  # 2050: H2 mobility shared with freight
)


# optional flooding submodel (off: NAPLES.flooding stays None); switch on with
# dataclasses.replace(NAPLES, flooding=NAPLES_FLOODING). Event model: pluvial calibration of D2.4 Table 12 on the
# city area of 119,888,166 m2, drainage off as in the calibration, no sea inflow [T]; design event of the Zenodo file
# (88 mm in 72 h) [T]. City scale (volume-curve mode): SFINCS runs of D3.4 on the municipal boundary (GISCO LAU
# IT_063049, depth >= 0.05 m; scripts/build_naples_flooding.py) [D]; volume-area curve from the runs without measures
# except the high-end sea level; storage of the measures as the mean volume difference over the six scenarios [D];
# area per metre of sea-level rise from the 2050/2100 pairs of SSP2-4.5 and SSP5-8.5 [D]; sea-level rise 0.2 m by 2050
# (SSP2-4.5, D3.4) [L]. Measure paths scale with the scenario PI.
_NAP_FL = _THIS_DIR / "data" / "flooding_naples"


def _naples_flooding() -> "FloodingConfig":
    from flooding import EventParameters

    return FloodingConfig(
        event_csv=str(_NAP_FL / "design_event.csv"),
        area_ref_km2=8.0037, area_30cm_ref_km2=4.1994,
        event=EventParameters(area_m2=119_888_166.0),
        volume_ref_million_m3=5.7963,
        area_curve={5.3088: 7.2108, 5.5343: 7.3224, 5.7963: 8.0037, 8.5357: 11.4363, 8.9094: 11.5875},
        area_30cm_curve={5.3088: 3.5559, 5.5343: 3.6756, 5.7963: 4.1994, 8.5357: 6.4620, 8.9094: 6.6429},
        measure_storage_million_m3={"sponge_city": 0.950, "secap_infiltration": 0.073},
        sea_area_km2_per_m=0.334, sea_area_30cm_km2_per_m=0.378,
        sea_level_rise_m={2019: 0.0, 2050: 0.2},
        # pathway (PI = 1): PAESC infiltration areas complete by 2030 [A], sponge-city scenario of D3.4 complete by
        # 2050 [A]; the KNOWING mitigation pathway has no flood measures
        measure_uptake={"secap_infiltration": {2019: 0.0, 2030: 1.0}, "sponge_city": {2019: 0.0, 2050: 1.0}},
    )


NAPLES_FLOODING = _naples_flooding()


# ---------------------------------------------------------------------------
# ABM light base year and populations (D47, D52): rates, length and door-to-door time per zone,
# class and mode from the ABM light scenario exports; populations and their annual change from
# the ABM light demand inputs (abm_base_year/abm_light_population.csv)
# ---------------------------------------------------------------------------

def _abm_population_increase(region: str) -> tuple[dict, dict, dict]:
    import csv

    rows = list(csv.DictReader(open(Path(__file__).parent / "abm_base_year" / "abm_light_population.csv")))
    pop = {(r["year"], r["area"]): float(r["population"]) for r in rows if r["region"] == region}
    years = [("base", 2019), ("2030", 2030), ("2040", 2040), ("2050", 2050)]
    inc = {"core": {}, "surrounding": {}}
    for area in inc:
        for (y0, a), (y1, b) in zip(years, years[1:]):
            rate = (pop[(y1, area)] - pop[(y0, area)]) / (b - a)
            inc[area][a] = rate
            inc[area][b - 1] = rate
        inc[area][2050] = inc[area][2049]
    return {"internal": pop[("base", "core")], "od": pop[("base", "surrounding")]}, inc["core"], inc["surrounding"]


def _apply_abm(city: "CityConfig", data_file: str, region: str, od_population_scale: float = 1.0, **options) -> None:
    """ABM light base year and populations of a city; ``od_population_scale`` scales the population of the
    surrounding (origin-destination) zone and its annual change, where that population is calibrated rather than
    taken from the ABM light demand inputs."""
    data = _json.loads((Path(__file__).parent / "abm_base_year" / data_file).read_text())
    m = city.mobility
    m.initial_trip_rate = _abm_table(data, "rate")
    m.initial_travel_speed = _abm_table(data, "speed_kmh")
    m.trip_length_by_mode = _abm_table(data, "length_km")
    m.travel_time_by_mode = _abm_table(data, "time_h")
    m.initial_trip_length_internal = tuple(data["centroid_km"]["internal"][c] for c in ("short", "medium", "long"))
    m.initial_trip_length_od = tuple(data["centroid_km"]["origin destination"][c] for c in ("short", "medium", "long"))
    pops, inc_int, inc_od = _abm_population_increase(region)
    m.population_internal, m.population_od = pops["internal"], pops["od"]
    m.pop_net_increase_internal, m.pop_net_increase_od = inc_int, inc_od
    if od_population_scale != 1.0:
        m.population_od *= od_population_scale
        m.pop_net_increase_od = {y: v * od_population_scale for y, v in inc_od.items()}
    for k, v in options.items():
        setattr(m, k, v)
    if options.get("mode_choice") == "logit" and "lever_calibration" not in options:
        m.lever_calibration = dict.fromkeys(m.lever_calibration, 1.0)  # start values, replaced by the fit


_apply_abm(TALLINN, "tallinn.json", "tallinn", road_pricing_km_scale=8.292 / 7.96)
_ABM_LOGIT = dict(mode_choice="logit", logit_scale=0.25, logit_adjustment=0.67, network_capacity=None,
                  push_levers_by_compliance=True, shorter_trips_rechoose_mode=True)
# value of time: HEATCO D5 Table 0.3/0.4 car, short trips (30 % commute, 60 % other, 10 % business),
# updated to 2019 with GDP per capita elasticity 0.7 and HICP (Eurostat): Italy 14.0, Germany 14.0 EUR/h (D52)
# joint fit on the ABM light export (D52) with the adjustment rate bounded to 0.5 (author decision of 11 December
# 2026, docs/smoothing.md, scripts/refit_smoothing.py variant c2): squared error pathways 0.0068, effects 0.0006;
# scale and factors act only as products (identifiability, docs/calibration.md)
_apply_abm(NAPLES, "naples.json", "naples", road_pricing_od_km=8.4, road_pricing_km_scale=6.987 / 8.26, value_of_time_base=14.0,
           **{**_ABM_LOGIT, "logit_scale": 0.0694, "logit_adjustment": 0.5000},
           lever_calibration={"capacity": 0.328, "parking": 6.528, "area_toll": 0.155, "road_pricing": 2.764, "cycling": 3.958, "pt_traveltime": 0.739, "distance": 0.296, "car_passenger": 3.108})
# surrounding-zone population calibrated to the passenger transport final energy 2019 of MAED-City (D3.5,
# 14,661 GWh, 50 % OD rule, vehicle-km from car-driver km): 1.288 x the ABM light value of 1.316 million = 1.695
# million [A]
# joint fit on the ABM light export with the corrected base year (D52) and the reference trend below:
# squared error pathways 0.0139, effects 0.0017; parking, cycling and car passenger at their bounds (the ABM
# policy run lowers car passenger, which the car-side levers cannot reproduce). Road pricing refitted alone
# (December 2026): the joint fit had left it at its lower bound 0.01 (effect 0.00 pp against -3.16 pp); 10.5
# minimises the squared error of the pathways and of its own effect (0.0072 -> 0.0047; effect -1.45 pp, pathway
# max error 4.09 -> 3.55 pp); the full ABM effect would need about 22 and overshoot the pathway by 6 pp
_apply_abm(SOUTH_WESTPHALIA, "swf.json", "SWF", od_population_scale=1.2881, spatial_structure="polycentric_rural", road_pricing_od_km=8.4, road_pricing_km_scale=8.909 / 8.37, value_of_time_base=14.0,
           # adjustment rate bounded to 0.5, other parameters unchanged (author decision of 11 December 2026,
           # docs/smoothing.md)
           **{**_ABM_LOGIT, "logit_scale": 0.0072, "logit_adjustment": 0.5000},
           # cycling refitted alone (issue #8): joint fit ended at the bound 0.01, which switched the measure off; 0.273
           # reproduces the ABM light bicycle-share effect 2040 (+0.38 against +0.35 pp)
           lever_calibration={"capacity": 0.253, "parking": 100.000, "road_pricing": 10.5, "cycling": 0.273, "pt_traveltime": 6.464, "distance": 1.048, "car_passenger": 0.010})
# trend of the reference against the car (utility units, linear from 2019), fitted to the ABM light reference
# shares 2030/2040/2050 at PI = 0: RMS 0.3 pp (without it the reference stays at the 2019 split)
SOUTH_WESTPHALIA.mobility.reference_utility_trend = {
    "public transport": {2019: 0.0, 2050: 0.2246},
    "car passenger": {2019: 0.0, 2050: -0.2234},
    "bicycle": {2019: 0.0, 2050: 0.1784},
    "walk": {2019: 0.0, 2050: 0.1784},
}
# vehicle-km from car-driver km (occupancy from the mode choice, as ABM light) and the specific consumption of
# fossil cars fitted to the MAED-City BAU passenger transport energy 2050 (D3.5 5.3.3.2: 12.6 TWh) [A]
SOUTH_WESTPHALIA.transport_energy.vkm_from_driver_km = True
SOUTH_WESTPHALIA.transport_energy.car_fossil_efficiency_index = {2019: 1.0, 2050: 0.854}


def _granollers_tables(m: "MobilityConfig") -> tuple[dict, dict]:
    """Length and door-to-door time per zone, class and mode for Granollers (no ABM light export): the class
    centroids scaled per mode to its mode-specific mean length, time = length / speed + access time (D55)."""
    classes = ("short", "medium", "long")
    length, time = {}, {}
    for z, cen in (("internal", m.initial_trip_length_internal), ("origin destination", m.initial_trip_length_od)):
        zi = 0 if z == "internal" else 1
        length[z] = {c: [0.0] * 5 for c in classes}
        time[z] = {c: [0.0] * 5 for c in classes}
        for k, mode in enumerate(MODES):
            w = [m.initial_trip_rate[z][c][k] for c in classes]
            mean = sum(wi * ci for wi, ci in zip(w, cen)) / sum(w)
            ratio = m.mode_specific_trip_length[z][mode] / mean
            for i, c in enumerate(classes):
                length[z][c][k] = cen[i] * ratio
                time[z][c][k] = length[z][c][k] / m.initial_travel_speed[z][c][k] + m.access_time_by_mode[mode][zi]
    return length, time


_g = GRANOLLERS.mobility
_g.trip_length_by_mode, _g.travel_time_by_mode = _granollers_tables(_g)
for _k, _v in dict(
    _ABM_LOGIT,
    initial_split_by_coping_type=True,
    value_of_time_base=13.5,  # HEATCO D5, Spain, updated to 2019 (D55)
    road_pricing_od_km=3.8,  # mean internal car trip
    street_green_by_pi=True,
    # perceived-time levers as in the ABM light cities (D41); cycling: mean of the three measure tables
    cycling_resistance_reduction={2019: 0.0, 2030: 0.231, 2040: 0.35, 2050: 0.467},  # 2030: 66 % of 2040 (pathway figure)
    traffic_calming_time_bonus={"walk": {2019: 0.0, 2030: 0.025, 2040: 0.05, 2050: 0.075},
                                "bicycle": {2019: 0.0, 2030: 0.0125, 2040: 0.025, 2050: 0.0375}},
).items():
    setattr(_g, _k, _v)
# transferred (D55, D56): similarity-weighted donors, scale and adjustment as their weighted means, lever factors
# fitted to the single-measure effects implied by their semi-elasticities at the intensities of the pathway figure
# (knowing-city-dashboards cities/granollers/scripts/transfer.py); car occupancy (v8 factor kept) is not a measure of
# the pathway. The pathway figure: measures partly taken over from other demonstrators, aligned with the available city
# strategy and discussed with stakeholders (Martin Zach, 18 December 2026); D3.4b lists the actions only qualitatively.
# rerun on 12 December 2026 with the donor values after the adjustment-rate decision of 11 December 2026
_g.logit_scale, _g.logit_adjustment = 0.1922, 0.5000  # donor weights Tallinn 0.73, Naples 0.27, South Westphalia 0.00 (D56)
# street greening is part of the pathway (decision of Martin Zach, 18 December 2026, paper Task G2): adaptation
# measure (1) of the pathway figure (at least 2,000 trees and 7,300 m² shrubs by 2030, continued) and D3.4b section 4.2
# (Avinguda Sant Esteve 4 to 2 lanes with trees, greening of the centre's streets with 2,000 trees, green axes by
# 2030); the transfer has no donor effect, so the v8 utility shift (+2 active, +1 PT, -2 car, ramp 0.5 / 0.75 / 1 in
# 2030 / 2040 / 2050) is taken at factor 1 [A]
_g.lever_calibration = {"capacity": 0.473, "parking": 2.208, "road_pricing": 0.827, "cycling": 1.193, "pt_traveltime": 0.669, "car_passenger": 0.758, "street_green": 1.0}

# MAED-City BAU of D3.x as reference trajectories of the energy levers (D58): annual growth per sector group from
# the BAU results (Tallinn D3.3 5.3.3.2: households 2,893 -> 3,044 GWh, services 2,028 -> 2,723 GWh,
# manufacturing 20 % and passenger transport 15 % of 9,770 GWh in 2050; Naples D3.4a: households -1 %/a, services
# +0.8 %/a, industry +0.9 %/a, transport -0.4 %/a; South Westphalia D3.5 5.3.3.2: manufacturing 15.1 -> 18.8 TWh,
# buildings 29 % and passenger transport 12.6 TWh of 50.2 TWh in 2050); freight and other passenger fuels as the
# remainder of the stated total. Granollers has no MAED-City results: its reference keeps the energy intensity per
# inhabitant of 2019, every group grows with the population (60,108 -> 76,500 by 2050: 0.78 %/a) [A].
TALLINN.energy_demand.bau_growth = {"households": 0.00164, "services": 0.00955, "industry": 0.01367,
                                    "freight": -0.00483, "transport_other": -0.00483}
NAPLES.energy_demand.bau_growth = {"households": -0.010, "services": 0.008, "industry": 0.009,
                                   "freight": -0.004, "transport_other": -0.004}
SOUTH_WESTPHALIA.energy_demand.bau_growth = {"households": -0.00347, "services": -0.00347, "industry": 0.00709,
                                             "freight": -0.00151, "transport_other": -0.00151}
GRANOLLERS.energy_demand.bau_growth = dict.fromkeys(("households", "services", "industry", "freight", "transport_other"),
                                                 round((76500 / 60108) ** (1 / 31) - 1, 5))
# household cooling of the MAED-City BAU (decision on the BAU cooling row): AC share x specific cooling requirement
# per dwelling of the BAU against the CETS in 2050, same dwellings and CDD in both [L]. Tallinn D3.3 Table 5:
# 3.39 % x 164.1 against 3.39 % x 129.5 kWh/dw; Naples D3.4a Table A-15: 55.6 % x 1,227.4 against 56.8 % x 772.1
# kWh/dw (Table A-17 gives 1,083.5 kWh/dw for the CETS; A-15 matches the CETS row of the model); South Westphalia
# D3.5 Table 11: 7.41 % x 748.2 against 9.38 % x 591.1 kWh/dw. The ratio rises linearly from 1 in 2019 [A].
TALLINN.energy_demand.bau_row_ratio = {"hh_cooling_electric": {2050: (3.39 * 164.1) / (3.39 * 129.5)}}
NAPLES.energy_demand.bau_row_ratio = {"hh_cooling_electric": {2050: (55.6 * 1227.4) / (56.8 * 772.1)}}
SOUTH_WESTPHALIA.energy_demand.bau_row_ratio = {"hh_cooling_electric": {2050: (7.41 * 748.2) / (9.38 * 591.1)}}

# reference EV fleet share of the MAED-City BAU (D59): share of e-cars in passenger transport stays at its base
# value (Tallinn D3.3 Table 5: 0.4 % intracity, 0.3 % intercity in 2050; Naples D3.4a Table A-15: 0.71 % / 1.46 %;
# South Westphalia D3.5 Table 11: 0.2 % / 0.2 %); the model's 2019 value is kept
TALLINN.mobility.ev_bau_trajectory = {2019: 0.03, 2050: 0.4}
NAPLES.mobility.ev_bau_trajectory = {2019: 0.3, 2050: 1.0}
SOUTH_WESTPHALIA.mobility.ev_bau_trajectory = {2019: 0.2, 2050: 0.2}
GRANOLLERS.mobility.ev_bau_trajectory = {2019: 0.2, 2050: 0.2}  # no MAED-City BAU: fleet share of 2019 kept [A]
# land use (D3.5 5.2, Table 31): CLUMondo sink and the land-based measures of the integrated pathway (afforestation
# +15 % of the forest area into cropland and pasture, reforested backlanes, calamity areas to climate-adapted mixed
# forest); the gradual afforestation run, as D3.5 Table 31 names no speed [A]; wind turbines from the supply [T]
SOUTH_WESTPHALIA.land_use = LandUseConfig(xlsx_path=_resolve_data_path("LULC_SWF_CLUMondo.xlsx"),
                                          wind_loss_profile="direct_and_edge")
# electrolysers follow the industry hydrogen demand of the run (IESopt 2,621 GWh electricity for 1,662 GWh hydrogen in
# 2050, D3.5); with every energy lever at its multiple 1 the path is the IESopt path
SOUTH_WESTPHALIA.energy_supply.electrolysis_follows_h2_demand = True
# Naples likewise (IESopt 157 GWh electricity for the 99 GWh hydrogen demand of 2050, D3.4a); the outputs at PI 0, 0.5
# and 1 are unchanged, and a dashboard without an electrolysis lever keeps its reference
NAPLES.energy_supply.electrolysis_follows_h2_demand = True

# optional microclimate submodel (off: NAPLES.microclimate stays None); switch on with
# dataclasses.replace(NAPLES, microclimate=NAPLES_MICROCLIMATE), together with NAPLES_FLOODING. Calibration table
# from scripts/build_naples_microclimate.py: PALM-4U runs of D3.4 section 5.3 (Zenodo 10.5281/zenodo.18329617), the
# SECAP greening areas (268.6 ha of paving replaced by shrubs) on the municipal land inside the PALM domain:
# +0.011 K tmax and +0.078 K tmin per percentage point of sealed area [D]; trees and buildings do not change in the
# runs and get no coefficient. The greening is the SECAP measure of the SFINCS runs, so it follows the uptake of
# the flooding measure secap_infiltration; all greening areas lie inside the PALM domain [A]. The CDD of MAED-City
# (326 -> 610) contain no measure effect [A]; relative CDD change per K 0.335 from ISIMIP3b daily mean temperature
# 2005-2020 at 40.85 N, 14.27 E, CDD base 22 C, mean of five GCMs (0.32-0.35) [D].
NAPLES_MICROCLIMATE = MicroclimateConfig(
    calibration_csv=_resolve_data_path("mc4_cal_naples.csv"),
    city_area_km2=119.17,  # GISCO LAU 2021 IT_063049 [D]
    beta=0.335,
    unseal_uptake_measure="secap_infiltration",
    unseal_ha_at_full_uptake=268.6,
    cdd_includes_pathway=False,
)

# optional microclimate of Granollers (off: GRANOLLERS.microclimate stays None); switch on with
# dataclasses.replace(GRANOLLERS, microclimate=GRANOLLERS_MICROCLIMATE). Calibration table from
# scripts/build_granollers_microclimate.py: PALM-4U runs of D3.4 (Zenodo 10.5281/zenodo.18328226), the Connecta Natura
# measures B2-B4 (2.12 ha of paving turned into vegetation) on the municipal land inside the PALM domain: +0.0167 K
# tmin per percentage point of sealed area [D]; the tmax change does not differ from the placebo spread and is set to
# 0 [A]. The pathway figure unseals 26,880 m2 by 2030: 1.268 times the PALM run, built up linearly from 2019 [L]. Trees
# get no coefficient (18 tree cells in the run). CDD constant (no measure effect) [A]; relative CDD change per K from
# Naples (0.335) [T].
GRANOLLERS_MICROCLIMATE = MicroclimateConfig(
    calibration_csv=_resolve_data_path("mc4_cal_granollers.csv"),
    city_area_km2=14.95,  # GISCO LAU 2021 ES_08096 [D]
    beta=0.335,
    policy_unseal={2019: 1.268, 2050: 1.268},  # 2.688 ha / 2.12 ha of the PALM run
    cdd_includes_pathway=False,
)

# optional flooding submodel in risk-table mode (off: GRANOLLERS.flooding stays None); switch on with
# dataclasses.replace(GRANOLLERS, flooding=GRANOLLERS_FLOODING). InfoWorks ICM runs of the Congost basin of D3.4b
# (section 4.3.1, Zenodo 10.5281/zenodo.18232841 damage per parcel, 10.5281/zenodo.18233312 hazard mesh;
# scripts/build_granollers_flood_risk.py) [D]: climate r = reanalysis 2000-2020, a = SSP5-8.5 2080s, b = SSP1-2.6
# 2080s; configuration 1 = current land use, 2 = Conecta Congost Natura 2025 (6.688 ha re-naturalised). Climate
# weight linear between the period centres 2010 and 2085 [A]; damages at 2026 prices without exposure growth [A].
# Pathway (PI = 1): Conecta Congost Natura complete by 2025 (Next Generation EU project) [L].
GRANOLLERS_FLOODING = FloodingConfig(
    risk_table_csv=_resolve_data_path("flood_risk_granollers/risk_table.csv"),
    risk_climate_ref="r",
    risk_climate_future="a",
    risk_climate_weight={2010: 0.0, 2085: 1.0},
    risk_configuration_ref="1",
    risk_measures={"conecta_congost": "2"},
    measure_uptake={"conecta_congost": {2019: 0.0, 2025: 1.0}},
)

# optional heat-health submodel (off: SOUTH_WESTPHALIA.heat_health stays None); switch on with
# dataclasses.replace(SOUTH_WESTPHALIA, heat_health=SOUTH_WESTPHALIA_HEAT_HEALTH). Inputs from
# scripts/build_swf_heat_health.py: DLNM of region Central (NRW), Winklmayr et al. 2022 [L]; population, deaths and
# projection of the five districts (IT.NRW) [D]; one land-cover class without microclimate (rural region) [A]; AC share
# 4.8 % (2019) -> 9.4 % (2050) of D3.5 Table 13 [L] as logistic diffusion (K = 0.6) [A]; climate driver ISIMIP3b at
# 51.1 N, 8.0 E, central member MPI-ESM1-2-HR / SSP3-7.0 [A]. No household cooling row (ac_kwh_per_household = 0):
# the MAED tables of SWF keep their cooling demand.
_SWF_HH = _THIS_DIR / "data" / "heat_health_swf"


def _driver_value(path: Path, gcm: str, ssp: str, year: int, column: str) -> float:
    """One value of a climate driver csv; NaN while the driver is not built."""
    import csv

    if not path.exists():
        return float("nan")
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["gcm"] == gcm and row["ssp"] == ssp and int(row["year"]) == year:
                return float(row[column])
    return float("nan")


SWF_HEAT_DAYS_2024 = _driver_value(_SWF_HH / "climate_driver.csv", "mpi-esm1-2-hr", "ssp370", 2024, "heat_days")
SOUTH_WESTPHALIA_HEAT_HEALTH = HeatHealthConfig(
    rr_csv=str(_SWF_HH / "rr.csv"), week_profile_csv=str(_SWF_HH / "week_profile.csv"),
    rates_csv=str(_SWF_HH / "rates.csv"), population_csv=str(_SWF_HH / "population.csv"),
    climate_file=str(_SWF_HH / "climate_driver.csv"), class_state_csv=str(_SWF_HH / "class_state.csv"),
    lambda_json=str(_SWF_HH / "lambda.json"),
    ac0=0.0554,  # 2024 on the line 4.8 % (2019) -> 9.4 % (2050), D3.5 Table 13 [L]
    ac_r0=0.0245,  # logistic rate through 4.8 % and 9.4 % with K = 0.6 [A]
    hd_ref=SWF_HEAT_DAYS_2024,
    crown_m2={"young": 0.0, "mature": 0.0}, crown_growth=(0.0, 0.0, 0.0),
    climate_gcm="mpi-esm1-2-hr", climate_ssp="ssp370", base_year=2024, end_year=2050,
    age_curves={"0-64": ("w0", "sh0"), "65-74": ("w6574", "sh6574"), "75+": ("w75", "sh75")},
    class_population={"0-64": ("pop_all",), "65-74": ("pop_all",), "75+": ("pop_all",)},
    warm_weeks=(15, 40),  # summer half-year of the DLNM [L]
    street_exposure_share=0.0, population_from_city=False,
    # the DLNM refers to the weekly mean of region Central, the driver to the Sauerland grid cell: DWD NRW area mean
    # minus the cell, JJA 1991-2014 (scripts/build_swf_heat_health.py) [D]; heat days stay those of the cell, as hd_ref
    climate_shift_k=0.8, heat_days_shift=0.0)


# external city configurations: KNOWING_CITY_CONFIGS lists Python files (separated by os.pathsep) that build
# CityConfig objects from the classes above; their upper-case CityConfig names are added to this module, so that
# runners and regsim find them like the demonstrators. Cities with non-public data live in their own repositories.
def _load_external_cities() -> list[str]:
    import importlib.util
    import os
    import sys

    added = []
    for i, path in enumerate(p for p in os.environ.get("KNOWING_CITY_CONFIGS", "").split(os.pathsep) if p):
        spec = importlib.util.spec_from_file_location(f"_external_city_config_{i}", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load city configuration {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        for name, value in vars(module).items():
            if name.isupper() and isinstance(value, CityConfig):
                if name in globals():
                    raise ValueError(f"{path}: {name} already defined")
                globals()[name] = value
                added.append(name)
    return added


EXTERNAL_CITIES = _load_external_cities()
