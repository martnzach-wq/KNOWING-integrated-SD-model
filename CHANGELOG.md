# Changelog

All changes of model behaviour or of the golden files in `tests/golden/` are listed here with their reason.

## Unreleased

### Added

- Mobility: `MobilityConfig.reference_utility_trend_traffic_types` (default: internal and origin-destination trips, as
  before) restricts the reference trend to a traffic type, for a trend fitted to a survey of residents (Graz). The
  default keeps every result; golden files unchanged.
- Mobility: `MobilityConfig.new_resident_split` ("base_year", default, as Vensim; or "current"): mode split of the
  trips of new residents (paper Task G1, `scripts/new_resident_split.py`). The default keeps every result; golden
  files unchanged.
- Energy supply: district heat from heat imports, heat-only biomass boilers and fossil CHP plants of the supply
  table (`EnergySupplyConfig.dh_chp_boiler_import_heat`, default False as in Vensim). Switched on, they fill the gap
  between heat demand and the other sources in this order, each at most its stated or capacity-scaled output,
  before the electric boilers; they carry no emissions of their own (the CHP fuel is counted with the CHP
  electricity). New outputs `heat_fossil_chp`, `heat_biomass_boiler`, `heat_import`: the golden files of energy supply
  gain these three columns.

### Fixed

- Mobility: trips of the population change (Vensim `TR DemandIncreasePop`), left out of the port until now. New
  residents make the base-year trips per person, split as the base-year trips, for the annual population change of ABM light. The Vensim
  equation multiplies its population data, which are per month, by 12 and adds the same trips; the port, with annual
  data, has no factor 12 (`docs/port_verification.md`, section "Time unit of the published mobility model"). Before, the number of trips
  stayed constant and the distance per inhabitant fell with a growing population. Golden files change for Tallinn
  (population +19.5 % 2019-2050; transport final energy 2050 at PI = 0 +9.7 %), Naples (-6.2 %; -6.2 %) and South
  Westphalia (-8.3 %; -2.7 %); Granollers has no population change. The calibration targets still pass; Tallinn's
  pathway fit improves (RMSE 1.02 -> 0.79 pp, `docs/calibration.md`), so no parameter was refitted.
- Energy supply: the demand-filling fossil power falls by a tenth of its capacity each year
  (`EnergySupplyConfig.fossil_power_decay_per_year`, 0.1; Vensim `ES phase out fosssile`) instead of dropping to
  zero after 10 years (`fossil_power_phases_out_after_10y`, removed). Fossil power of South Westphalia at PI = 0:
  515 GWh until 2029 and 0 from 2030 before, now 464 (2020), 180 (2029), 162 (2030), 20 GWh (2050); the step of
  -283 kt in 2030 of its reference is gone. Tallinn: 30.2 GWh until 2029 before, now 27.2 (2020), 9.5 (2030),
  1.2 GWh (2050). Port verification: `power_fossil` max difference to Vensim 9.92 -> 1.15 GWh.

### Changed

- Granollers mobility (paper Task G2): street greening, adaptation measure (1) of the pathway figure, enters the
  pathway with the utility shift of the first Granollers model v8 (+2 walking and cycling, +1 PT, -2 car, ramp 0.5 /
  0.75 / 1 in 2030 / 2040 / 2050); its lever factor rises from 0 to 1 (`lever_calibration["street_green"]`), decided
  by Martin Zach on 18 December 2026. Golden files of Granollers change: at PI = 1 in 2050 the fossil car km per
  resident fall from 745 to 589, the car pkm share (driver and passenger) from 59.3 % to 46.8 % and the total emissions
  from 33.04 to 30.59 kt. PI = 0 is unchanged.
- Tallinn microclimate (paper Task F): the feature effects are those of the published Vensim calibration
  (`mc1.cin` of Submodel_MicroClimate_v4, Zenodo 10.5281/zenodo.18420255; new `MicroclimateConfig.lam`), with one
  shift per class that reproduces the 2019 levels; decided by Martin Zach on 17 December 2026. Before, lambda came
  from the within-class changes of the PALM-4U runs and gave building development a cooling effect; now sealed area
  and buildings warm and trees cool, as in D2.4 Figure 28. `output_scale` refitted to the city means of the rasters,
  {tmax: 1.982, tmin: 0.882}; largest deviation 0.054 K (Tmin 2030; tolerance 0.06 K). Beta 0.078 -> 0.082 per K.
  `microclimate.calibrate` gains the estimators `pooled` and `joint` (`MicroclimateConfig.fit_method`, default
  `within`); `scripts/microclimate_fit_tallinn.py` compares them with the Vensim values. Golden files change for
  Tallinn only: microclimate at PI = 0 and 1 (2050 BAU Tmax -0.082 -> +0.041 K, Tmin -0.076 -> +0.018 K; PI = 1
  Tmax -0.177 -> -0.178 K, Tmin -0.180 -> -0.141 K), cooling degree days at PI = 0 and with them the electric
  cooling demand (at most +0.9 %, 2050 15.118 -> 15.236 CDD); other outputs at PI = 0 change by at most 4e-6
  relative. Results at PI = 1 outside the microclimate are unchanged.
- Tallinn microclimate: `output_scale` fitted to the means of the PALM-4U scenario rasters within the city boundary
  (GISCO LAU 2021) instead of the whole model domain, {tmax: 1.12, tmin: 1.316} instead of {0.481, 1.203}. Within the
  boundary the raster levels match the class table the model is calibrated on (2019 Tmax 29.65 against 29.66 °C,
  Tmin 21.18 against 21.14 °C); the domain, three times the city, includes sea and surroundings
  (`scripts/microclimate_checks_tallinn.py`, `docs/handover_paper.md` Task E1). `calibration_targets.PALM_DT` follows
  (Tmax -0.09/-0.10/-0.18 K, Tmin -0.06/-0.11/-0.18 K; largest error 0.047 K, Tmax 2030). Golden files change for
  Tallinn only: `tmax`/`tmin` and their feature parts (feature cooling of the pathway 2050 Tmax -0.076 -> -0.177 K,
  Tmin -0.165 -> -0.180 K); β is cross-calibrated after the scaling (0.116 -> 0.078 per K), so the CDD of the full
  pathway stay at the D3.3 reductions. At PI = 0 the CDD change by up to 0.0015 (1e-4 relative), and with them
  cooling energy and the car shares by less than 1e-7 relative; PI = 1 energy and mobility are unchanged.

- Energy supply: `dh_chp_boiler_import_heat` switched on for Tallinn (Peat CHP heat, 25.95 GWh in 2019, 0 in 2050)
  and South Westphalia (Natural Gas CHP 18 and Peat CHP 64 GWh in 2019, 0 in 2050); Granollers and Naples have none of
  these rows. Their heat no longer goes to the electric boilers, so the electricity demand, net import and grid-import
  emissions fall; the port deviates from Vensim here (`docs/port_verification.md`). Golden files of energy supply
  change for both cities. Total emissions (kt): Tallinn 2019 2,607.9 -> 2,587.5, PI = 0 2030 1,429.4 -> 1,424.2 and
  2050 1,050.4 -> 1,049.9, PI = 1 2030 1,178.6 -> 1,176.1, 2050 unchanged 148.7; South Westphalia 2019 10,938.8 ->
  10,906.4, PI = 0 2030 9,846.7 -> 9,834.3 and 2050 8,364.0 -> 8,363.2, PI = 1 2030 6,428.3 -> 6,420.3, 2050
  unchanged 196.5 (README results table). Final energy demand is unchanged.

- `docs/calibration.md`: new section "Adjustment rate" with the literature basis of the bound 0.5 (short-run /
  long-run elasticity ratios of the partial adjustment model, inertia in panel studies of mode choice). New
  provenance type `literature` in `docs/data_provenance.csv`; `logit_adjustment` of Tallinn, Naples and South
  Westphalia moves from `assumed` to `literature`. New `docs/limitations.md`. No model or golden-file change.

## 1.0.0-rc1 - 2026-12-12

### Added

- `interpolation.py` and `CityConfig.interpolation` (`"linear"` | `"pchip"`): keyframe trajectories of all
  sub-models (measure series, grid emission factor, MAED-City rows, PALM-4U states, EV curves and the other
  keyframe series) can be interpolated with PCHIP. Default `"linear"` for every city, so model behaviour and golden
  files are unchanged.
- Smoothing study (paper v5 addendum, Task C): `scripts/refit_smoothing.py` (joint refit with the adjustment rate at
  most 0.5, regsim `recalibrate_joint`; `docs/smoothing_refits.json`) and `scripts/make_smoothing_report.py`
  (`docs/smoothing.md`, `docs/smoothing_metrics.csv`, `docs/figures/smoothing_*.png`). Configuration unchanged
  pending the author decision.

### Changed

- Adjustment rate of the logit mode choice at most 0.5, time constant 1.44 years (author decision of 11 December
  2026, Task C5; basis `docs/smoothing.md`): Tallinn 0.6973 -> 0.5 and South Westphalia 1.0 -> 0.5 with the other
  parameters unchanged; Naples with the joint refit with the adjustment rate at most 0.5 (logit scale 0.0394 ->
  0.0694, lever factors from `docs/smoothing_refits.json`, variant `c2`; cycling 100 -> 3.958). The mode shares no
  longer follow the start of the measures in 2019 at once (largest kink of the car-driver share 2020 at PI = 1:
  Tallinn 0.668 -> 0.479, Naples 0.686 -> 0.330, South Westphalia 0.266 -> 0.138 pp). Golden files: mobility,
  energy demand and energy supply of Tallinn, Naples and South Westphalia at PI = 0 and 1; microclimate and land use
  unchanged; Granollers in the next entry. Pathway / single-measure
  RMSE: Tallinn 1.20 / 1.07 -> 1.02 / 1.01 pp, Naples 1.54 / 0.54 -> 1.54 / 0.47 pp, South Westphalia 1.57 / 1.27
  -> 1.70 / 1.22 pp. Emissions 2050 at PI = 1: Tallinn 144.1 -> 144.4 kt, Naples 198.1 -> 197.7 kt, South
  Westphalia 201.5 -> 202.7 kt; cumulative 2019-2050 at PI = 1: 34.88 -> 34.93, 46.02 -> 46.10, 157.10 -> 157.27
  Mt. `logit_adjustment` is listed in `docs/data_provenance.csv` as an author decision ("assumed").
- Granollers transfer rerun with the donor values after that decision (knowing-city-dashboards commit `e15090c`;
  `data/transfer_band_granollers/`): logit scale 0.1841 -> 0.1922, adjustment rate 0.7789 -> 0.5, donor weights
  Tallinn 0.73, Naples 0.27, South Westphalia 0.00; lever factors refitted (capacity 0.473, parking 2.208, road
  pricing 0.827, cycling 1.193, PT travel time 0.669, car passenger 0.758). Golden files: Granollers PI = 1
  (mobility, energy demand, energy supply); PI = 0 unchanged, as BAU carries no mode-choice lever. 2050 at PI = 1:
  car-driver share 51.6 -> 51.1 %, emissions 33.2 -> 33.0 kt (transport 17.58 -> 17.46 kt), final energy 1,350 ->
  1,349 GWh; cumulative 2019-2050 5.22 Mt unchanged at this precision. D69 band 2050 at PI = 1: weak end 34.6 kt,
  strong end 28.0 kt. Fig. 5 regenerated.
- `scripts/refit_smoothing.py` and `scripts/make_smoothing_report.py` run from the configuration before that
  decision (`PRE_DECISION`), so `docs/smoothing.md` stays reproducible as its basis.
- South Westphalia `lever_calibration["cycling"]` 0.01 -> 0.273 (author decision of 11 December 2026, issue #8):
  the joint fit ended at the bound 0.01, which switched the measure off; 0.273 is the refit value of
  `scripts/lever_identifiability.py` and reproduces the ABM light bicycle-share effect 2040 (+0.38 against +0.35 pp).
  Golden files: South Westphalia PI = 1 (mobility, energy demand, energy supply); PI = 0 and the other cities
  unchanged. Cycling effect on the car-driver share 2040 -0.01 -> -0.22 pp (ABM light -0.43); pathway RMSE
  1.58 -> 1.57 pp, MAPE 3.49 -> 3.85 %, max 3.55 -> 3.60 pp; effects RMSE 1.28 -> 1.27 pp; 2050 at PI = 1:
  car-driver share 52.80 -> 52.66 %, emissions 202.0 -> 201.5 kt, net import 620.4 -> 609.4 GWh; cumulative
  2019-2050 157.16 -> 157.10 Mt.
- Fig. 5 of the paper: `fig5_granollers_transfer` (emissions and car-driver share of Granollers with the D69
  transfer band) replaces `fig5_granollers_car_share`; new `paper/granollers_emissions_band.csv`. The variant with
  Tallinn's parameters stays in `paper/fig8b_granollers_car_share.csv`.
- `docs/port_verification.md`: the text of the South Westphalia 2050 balance is generated with its table.

### Added

- `scripts/software_facts.py` (`docs/software_facts.md`, `docs/software_facts.json`): program and repository size,
  tested Python versions, packages with minimum versions, run times, test counts and contact; and
  `scripts/make_paper_facts_v5.py` (`docs/paper_facts_v5.md`): results of the v5 repository tasks and every number
  quoted in draft v5 recomputed. `scipy>=1.15` added to `requirements.txt` and `pyproject.toml`
  (`scripts/lever_identifiability.py`; before installed only through PySD). No model change.

- `scripts/make_paper_references.py`, `data/zenodo_metadata.json` and `docs/paper_references.md`: citations of the
  published Vensim sub-models and domain-model data sets (latest version and the version used here, concept DOIs),
  HEATCO D5, regsim with the donor weighting and the commits that produced the Granollers weights (knowing-city-
  dashboards `c7fe8c8`, regsim `d055615`); `tests/test_paper_references.py`. No model change.

- South Westphalia accounting and electricity balance (issue #14): section "South Westphalia: waste incineration" of
  `docs/calibration.md` (`calibration_targets.swf_waste_table`): with the Tallinn factor of 379 t/GWh the waste CHP
  would add 156.5 kt in 2019 and 243.7 kt at PI = 1 in 2050; the direct CO2 against D3.5 (9,229.3 against 9,340 kt)
  does not contain it. `docs/port_verification.md`: electricity and hydrogen balance 2050 against IESopt NY 2050
  with sheet and cells (model net import 620.4 GWh, IESopt net export 220.9 GWh) and the inventory data needed for
  the land sink. `outputs/iesopt_model_2050.csv` regenerated from the current model (it predated the South
  Westphalia road-pricing refit and the BAU cooling rows; South Westphalia net import PI = 1 689.7 -> 620.4 GWh,
  Naples PI = 0 -352.0 -> -327.9 GWh). No model change.

- `paper/fig8b_granollers_car_share.csv`: the weak and strong ends of the D69 transfer band of Granollers as further
  variants (lever factors of `data/transfer_band_granollers/response_band.json`, copied from knowing-city-dashboards);
  `paper/README.md` describes the four variants (issue #13).

- `scripts/logit_no_effect.py`, `docs/logit_no_effect.json` and column `effect` of `docs/data_provenance.csv`
  (issue #9): every mobility parameter perturbed and the model run at PI = 0 and 1 with the logit and with the flow
  mode choice; 23 provenance rows have no effect under logit (new: the PT fare `pt_cost_by_zone` of Granollers,
  Naples and South Westphalia), 23 none in the current configuration. `docs/calibration.md` gives the provenance
  counts with and without them. `tests/test_logit_no_effect.py`. No model change.

- `scripts/lever_identifiability.py` and section "Identifiability" of `docs/calibration.md` (issue #8): profile of
  the joint-fit objective over the lever factors on a bound of the fit (0.01 to 100, regsim
  `sd_knowing.recalibrate_joint`), a refit of each alone from 0.001 to 10,000 and the 2050 sensitivity at the other
  end of the range. `tests/test_lever_identifiability.py`. No configuration change.

- `scripts/make_paper_figures.py`: Figures 1-5 of the paper (draft v5) from `paper/*.csv` into `paper/figures/`
  (PNG and PDF); the PALM-4U and ABM light points from `scripts/calibration_targets.py`. `tests/test_paper_figures.py`.

- `FloodingConfig.risk_climate_future` also takes a mix {climate: share} (shares adding up to 1; default a single
  code, no result change), e.g. SSP3-7.0 between the SSP1-2.6 and SSP5-8.5 runs of a domain model.

- Risk-table mode of the flooding sub-model (`FloodingConfig.risk_table_csv`, default `None`, no result change):
  damage, flooded area and volume of a domain model per climate, configuration and return period, interpolated
  between the reference and a future climate (`risk_climate_weight`) and between the configuration without and with
  each measure (`risk_measures`, uptake x PI); output expected annual damage over the return periods and the
  indicators of `risk_report_return_period`. `GRANOLLERS_FLOODING` (off: `GRANOLLERS.flooding` stays `None`) uses
  the Congost InfoWorks ICM runs of D3.4b (Zenodo 10.5281/zenodo.18232841, 10.5281/zenodo.18233312;
  `scripts/build_granollers_flood_risk.py`): reanalysis to SSP5-8.5 2080s, Conecta Congost Natura 2025 complete by
  2025. Expected annual damage 2050 4.90 million EUR without, 4.53 with the measure. `event_csv`, `area_ref_km2` and
  `area_30cm_ref_km2` now have defaults so that a risk-table configuration needs no event.

- Optional microclimate of Granollers, `GRANOLLERS_MICROCLIMATE` (off: `GRANOLLERS.microclimate` stays `None`, no
  result changes). `scripts/build_granollers_microclimate.py` builds `mc4_cal_granollers.csv` from the PALM-4U runs
  of D3.4 (Zenodo 10.5281/zenodo.18328226): Connecta Natura B2-B4, 2.12 ha of paving turned into vegetation; tmin
  0.0167 K per pp of sealed area within 50 m of the changed cells (placebo test against random placements of the
  mask), tmax 0 (no difference from the placebo); unsealing of the pathway figure 26,880 m2 by 2030
  (`policy_unseal` 1.268); CDD change per K 0.335 from Naples.

- `EnergyDemandConfig.bau_row_ratio` (default empty, no result change): the reference (BAU) trajectory of a row is
  the CETS row times a ratio BAU / CETS (1 in 2019, interpolated) instead of the 2019 row grown with its sector
  group. Set for household cooling in Tallinn, Naples and South Westphalia from the AC share and specific cooling
  requirement of the MAED-City BAU and CETS in 2050 (D3.3 Table 5, D3.4a Table A-15, D3.5 Table 11): 1.267 / 1.556 /
  1.000. The grown 2019 row kept the 2019 cooling in the BAU although its CDD rise as in the CETS, so cooling was
  higher in the pathway than in the BAU and the household lever raised it.

- `MobilityConfig.lever_pi["ev_tempo"]` (default 1, no result change): brings the full-policy EV fleet path
  forward in time (tempo > 1) or delays it; year t takes the fleet share of 2019 + (t - 2019) x tempo, held at the
  2050 share once reached, so the fleet never goes beyond the pathway's 2050 share. For the strategy dashboards'
  backcast.
- `EnergyDemandConfig.lever_split[group]["mix_tempo"]` (default 1, no result change): brings the carrier mix of the
  CETS path of a sector group forward in time (tempo > 1) or delays it; year t takes the CETS shares of
  2019 + (t - 2019) x tempo, held at the 2050 mix once reached, so that no row turns negative (unlike a mix
  multiple above 1). For the strategy dashboards' backcast.
- Optional heat-health configuration for South Westphalia, `SOUTH_WESTPHALIA_HEAT_HEALTH` (off:
  `SOUTH_WESTPHALIA.heat_health` stays `None`, no result changes). `scripts/build_swf_heat_health.py` builds
  `data/heat_health_swf/`: log-RR by weekly mean temperature for 0-64, 65-74 and 75+ from the region-Central curves
  of Winklmayr et al. (2022) (lags 0 and 1, heat side above the thresholds of their Table 2, digitised from eSupplement
  Figure 7); population 2024-2050 and death rates of the five districts (IT.NRW Kommunalprofile, NRW rates 2025);
  one land-cover class without microclimate; climate driver from the ISIMIP3b point series (`--isimip-raw`);
  `climate_shift_k` = 0.8 K, the offset between the regional DLNM temperature and the grid cell (DWD NRW area mean
  minus the cell, June-August 1991-2014; `dwd_nrw_summer_tm.csv`).
  `data/heat_health_swf/climate_driver.csv` built from the ISIMIP3b point series at 51.1 N, 8.0 E (five GCMs, three
  SSPs, 2024-2050).
- `scripts/make_paper_results.py`: data behind the paper figures (`paper/*.csv`) and quick-look plots.
- `scripts/port_verification.py`, `tests/test_port_verification.py`, `docs/port_verification.md`: the published
  Zenodo Vensim models run with PySD against the port; `pysd` added to `requirements-dev.txt`.
- Port verification of the land use (South Westphalia) and energy demand (Tallinn, South Westphalia) sub-models:
  the published `LULC_Submodel_012026.mdl` and `Knowing_Energy_submodel_simplified_fin.mdl` added unchanged; the
  land use copy for PySD removes the whitespace inside a quoted cell reference. No model change.
- Port verification: the supply tables of Tallinn, Naples and South Westphalia against the IESopt yearly balances
  of Zenodo 10.5281/zenodo.17608699, and the normal-year and heat-wave scenarios 2050 side by side. Provenance of
  the Naples and South Westphalia supply tables names the Zenodo record. `SOUTH_WESTPHALIA.energy_supply`
  sets `waste_fossil_ef_t_per_gwh = 0` explicitly (the default; no result change).
- `scripts/export_iesopt_weather.py` and `outputs/iesopt_*.csv`: IESopt weather years, the NY / HW 2050 range of
  the energy system and the position of the weather years in the South Westphalia climate band, for the dashboard
  (`docs/handover_dashboard_iesopt.md`).
- `scripts/fit_granollers.py` and `paper/granollers_recalibration.csv`: fits of the Granollers logit to the v8
  checkpoints (not used in any configuration).
- `behaviour_responses.csv`, decoded from `Responses.vdfx` of the Behaviour sub-model by
  `scripts/decode_responses_vdfx.py`, with `tests/test_behaviour_responses.py`.
- Land use sub-model for South Westphalia (`landuse.py`, `LandUseConfig`, issue #3): the carbon sink of the
  CLUMondo results of the published Vensim model (`LULC_SWF_CLUMondo.xlsx` = `allScenarios_Cchange_SD_Input.xlsx`,
  Zenodo 10.5281/zenodo.18412629, CC BY 4.0), in kt CO2 per year and reported separately from the energy emissions
  (as LULUCF): baseline sequestration and the measures of D3.5 Table 31 (afforestation, backlanes, climate-adapted
  mixed forest) x PI x lever share, and the land carbon lost on the land of new wind turbines (one-off 3,543 tC per
  turbine, fitted to the CLUMondo run; the turbines from the wind generation of the energy supply, so the avoided
  grid emissions are not counted twice). `tests/test_landuse.py`.
- `energy_supply.run_energy_supply` returns `power_wind` (wind generation, GWh).
- `EnergySupplyConfig.electrolysis_follows_h2_demand` (off by default): the electrolyser electricity follows the
  hydrogen demand of the energy demand run (IESopt path x run / CETS hydrogen demand) instead of the electrolysis
  lever; `energy_demand` returns `ED_CoreH2Demand` and `ED_CoreH2Demand_cets` (industry hydrogen). On for South
  Westphalia; with every energy lever at its multiple 1 the path equals the IESopt path.
- `TransportEnergyConfig.vkm_from_driver_km` (vehicle-km = car-driver km, the occupancy follows the mode choice) and
  `car_fossil_efficiency_index` (specific consumption of fossil cars over time); off / empty by default. Mobility
  returns `car_driver_share`.
- Land use: `wind_loss_profile` "direct_and_edge" (D3.5 Table 6 direct loss of 684 tC in the construction year,
  the rest of the 3,543 tC evenly over 25 years, D3.5 p. 13; total unchanged); fuelwood indicator
  `fuelwood_potential_gwh`, `bioenergy_demand_gwh`, `fuelwood_coverage` (forest area by species of the CLUMondo
  land-use change matrices x fuel assortment of D3.5 Table 2 / rotation 100 years x 2 MWh/m3 [A]; demand: biomass
  and biofuel rows and the biomass CHP fuel at 85 % efficiency [A]); `run_landuse(..., demand_results)`.
- `_apply_abm(..., od_population_scale=)`: scale of the surrounding-zone population and its annual change.
- Land-use measures in `scripts/lever_effects.py`, `tests/test_levers.py` and `docs/levers.md` (indicator: land sink
  2050).
- `MobilityConfig.reference_utility_trend`: optional trend of the reference in the logit mode choice (utility shift
  of a mode against the car, linear between the given years); empty by default.

### Recalibrated

- Granollers on the measures of the KNOWING pathway figure (m = 1) and a population-driven reference. Mobility
  series: road pricing 0 in 2030 and 0.30 EUR/km from 2040; cycling 66 % of the SUMP measures in 2030 (policy 1.0,
  resistance reduction 0.231), 100 % in 2040; no car-occupancy measure (v8: 0.5/1.5/1.5). Logit scale and
  adjustment 0.0781/0.7671 -> 0.1841/0.7789 (donor weights Tallinn 0.73, Naples 0.27, South Westphalia 0); lever
  factors refitted to the transferred single-measure effects (capacity 0.468, parking 2.217, road pricing 0.793,
  cycling 1.215, PT travel time 0.663). Energy reference: `bau_growth` 0.78 %/a for every group (2019 intensity per
  inhabitant, population 60,108 -> 76,500 by 2050); before, PI = 0 followed the CETS rows. EV reference
  `ev_bau_trajectory` 0.2 % (fleet share of 2019) [A]; before, BAU and pathway shared the 80 % curve. Emissions 2050:
  PI = 0 47.0 -> 249.1 kt, PI = 1 33.0 -> 33.2 kt. Golden files: Granollers PI 0 and 1. `scripts/lever_effects.py`:
  the Granollers energy-demand groups and the EV lever are active, car occupancy is inactive. The v8 checkpoints stay strict `xfail`
  comparisons.

- Tallinn microclimate refitted to the corrected PALM-4U record (Zenodo 10.5281/zenodo.25017130): the former
  `Tmax_2040.tif` duplicated 2050. Domain-mean Tmax change 2030/2040/2050 now -0.07/-0.04/-0.07 K;
  `output_scale["tmax"]` 0.543 -> 0.481 (least squares over the three years, as before), largest residual 0.051 K in
  2030; the PALM tolerance in `scripts/calibration_targets.py` 0.05 -> 0.06 K. Tmin and the CDD of the pathway are
  unchanged (beta cross-calibrated). Golden files: Tallinn microclimate `tmax`, `tmax_features`, `dT_mean`
  (PI 0 and 1, up to 0.032 K); PI 0 cooling degree days and the rows that follow them by less than 0.001.

- South Westphalia transport energy: vehicle-km from car-driver km; surrounding-zone population 1.316 million (ABM
  light demand inputs) x 1.288 = 1.695 million, calibrated to the passenger transport final energy of MAED-City in
  2019 (D3.5: 14,661 GWh; before 13,008 GWh); specific consumption of fossil cars -14.6 % by 2050, fitted to the
  MAED-City BAU passenger transport energy 2050 (12.6 TWh). Direct CO2: 2019 9,229 kt (D3.5: 9,340 kt; before
  8,832 kt), BAU 2050 8,301 kt (D3.5: 8,347 kt), PI = 1 2050 202 kt; final energy 2019 49.3 TWh (D3.5: 49.3 TWh).
  Mobility fit repeated: reference trend RMS 0.3 pp, squared error pathways 0.0139, effects 0.0017; the base-year
  split deviates by up to 0.10 pp from the ABM light aggregate (tolerance for South Westphalia 0.2 pp).
- South Westphalia land use: wind land loss with the direct-and-edge profile (2030: -99 instead of -256 kt CO2).
- South Westphalia mobility: reference trend fitted to the ABM light reference shares 2030/2040/2050 at PI = 0
  (first fit: public transport +0.239, car passenger -0.206, bicycle and walk +0.222 by 2050, RMS 0.2 pp; refitted
  with the transport energy calibration above to +0.2246, -0.2234 and +0.1784, RMS 0.3 pp; before: the
  reference stayed at the 2019 split, car share 67.8 % against 66.1 % in 2050), then the joint fit of logit scale
  and lever factors repeated: squared error pathways 0.0197 -> 0.0143, effects 0.0011 -> 0.0014. Parking, road
  pricing, cycling and car passenger stay at their bounds: the ABM policy run lowers the car passenger share to
  3.4 % in 2050, which the car-side levers cannot reproduce.

### Golden files

- `<city>/pi0/energy_demand.csv` and `energy_supply.csv` of Tallinn, Naples and South Westphalia: household cooling
  of the BAU from the MAED-City BAU (`EnergyDemandConfig.bau_row_ratio`, below) instead of the 2019 row grown with
  the household group. BAU cooling 2050: Tallinn 0.30 -> 0.49, Naples 25.6 -> 49.8, South Westphalia 7.1 -> 12.0 GWh;
  BAU total emissions 2050 +0.00 / +0.24 / +0.05 kt (2030 +0.01 / +1.39 / +0.26 kt). PI = 1 unchanged.
- `energy_supply.csv` of every city: new column `power_wind`; all other columns unchanged.
- `south_westphalia/pi0|pi1/land_use.csv`: new. `tests/test_regression.py` compares every golden file of a case.
- `south_westphalia/pi0|pi1/mobility.csv`, `energy_demand.csv`, `energy_supply.csv`: SWF recalibration (reference
  trend, surrounding-zone population, vehicle-km from car-driver km, fossil car efficiency path). Total emissions
  2019 / 2030 / 2050 (`docs/results_table.md`): PI = 0 10528.6 / 9600.4 / 8498.8 -> 10938.8 / 9827.3 / 8422.9 kt;
  PI = 1 10528.6 / 6223.2 / 211.4 -> 10938.8 / 6408.2 / 208.5 kt.
- `energy_demand.csv` of every city: new columns `ED_CoreH2Demand`, `ED_CoreH2Demand_cets`; all other columns
  unchanged.

### Changed

- South Westphalia: calibration factor of road pricing 0.01 -> 10.5 (golden files of South Westphalia PI = 1
  regenerated; other cities unchanged). The joint fit had left the lever at its lower bound, so its effect was
  0.00 pp against -3.16 pp in ABM light; refitted alone to the pathway shares and its own effect: effect -1.45 pp,
  pathway RMSE 1.87 -> 1.58 pp (max 4.09 -> 3.55 pp), effects RMSE 1.58 -> 1.28 pp. Car (driver + passenger)
  share 2050 at PI = 1 63.4 -> 60.2 % (ABM light 62.5 %).

- Zenodo citations use concept DOIs (all versions); `docs/port_verification.md` states the version compared (1.0).

## 0.9.0 - 2026-12-04

State after the publication preparation (tasks 1-9 of the handover of 4 December 2026). Not tagged; the release
follows once the paper's numbers are final. Model code as at `dedef08`.

### Added

- `scripts/run_model.py` (one CSV per sub-model for any demonstrator and PI) and the regression baseline
  `tests/golden/` with `tests/test_regression.py`; `run_tallinn_integrated.py` is a thin wrapper.
- `requirements-dev.txt`, `pyproject.toml`, GitHub Actions workflow (Python 3.11 and 3.13).
- `LICENSE` (Apache-2.0) and `NOTICE` (data under CC BY 4.0).
- Rewritten README with a generated results table (`scripts/make_results_table.py`).
- `docs/data_provenance.csv` (`scripts/make_data_provenance.py`).
- `tests/test_calibration_targets.py` and `docs/calibration.md` (`scripts/calibration_targets.py`,
  `scripts/make_calibration_report.py`).
- `tests/test_levers.py` and `docs/levers.md` (`scripts/lever_effects.py`).
- `tests/test_port_verification.py` and `docs/port_verification.md` (`scripts/port_verification.py`).
- `docs/development.md` (replaces `CONTEXT_HANDOFF.md`), `CITATION.cff`, `.zenodo.json`, this changelog.

### Changed

- Regression baseline, results table and paper scripts use the pkm method `centroid` (the default of
  `energy_demand.run_energy_demand`) instead of `mode_specific`. Decision of Martin Zach, 4 December 2026:
  `centroid` takes the ABM light trip lengths per zone, length class and mode, reproduces the ABM light
  base-year modal split exactly and the 901 kt direct CO2 of Tallinn in 2019 (MAED-City, D3.3) to 901.1 kt
  (`mode_specific`: 906.1 kt); `mode_specific` derives trip lengths from speeds and gives South Westphalia a
  car share of 94 % in 2019 against 79.5 % in ABM light. Golden-file changes: `energy_demand.csv` and
  `energy_supply.csv` of all cities (mobility and microclimate unchanged). Total emissions 2019 / 2050 at PI = 1:
  Tallinn 2596.7 / 145.3 -> 2607.9 / 144.1 kt; Granollers 311.9 / 32.9 -> 311.9 / 33.0 kt; Naples
  2281.3 / 190.7 -> 2432.5 / 198.1 kt; South Westphalia 10659.6 / 229.6 -> 10528.6 / 211.4 kt. The model code
  is unchanged.
