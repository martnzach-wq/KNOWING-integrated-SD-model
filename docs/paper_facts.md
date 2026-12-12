# Facts for the paper session

State of `main` on 11 December 2026: publication preparation (4 December), recalibration of all four
demonstrators (South Westphalia 7-9 December, Granollers, Tallinn microclimate and BAU cooling 10-11 December) and
the optional flooding and microclimate modules. Every number below
is taken from a generated file (`README.md` results table, `docs/calibration.md`, `docs/levers.md`,
`docs/port_verification.md`, `paper/`), each produced by a script in `scripts/`.

## 1. Commit

- Described state: `4b0613e` (`main` at `6918933` plus the paper results regenerated, `paper/README.md`).
- Model changes since the handover state `dedef08` (reasons in `CHANGELOG.md`): South Westphalia recalibration,
  land use sub-model `landuse.py` and optional heat-health configuration; Granollers recalibrated on the measures
  of the KNOWING pathway figure with a reference of its own; Tallinn Tmax refitted to the corrected PALM-4U record;
  BAU household cooling from the MAED-City BAU (Tallinn, Naples, South Westphalia); optional flooding (Naples,
  Granollers) and microclimate (Naples, Granollers) configurations, off by default. Not tagged; `v1.0.0` follows
  once the paper's numbers are final.
- Tests: 288 passed, 16 strict `xfail` (superseded targets, Granollers v8 trajectories), with PySD installed
  (`requirements-dev.txt`; without it the 26 port-verification tests are skipped).

## 2. Licence

Code and Vensim models under Apache-2.0, data files under CC BY 4.0; copyright AIT Austrian Institute of
Technology GmbH. Apache-2.0 meets the EMS requirement of freely available software, allows partners and cities to
reuse the model in their own (also closed) tools and adds a patent grant; CC BY 4.0 is the licence the Horizon
Europe Model Grant Agreement names for open data. Reasons in full: `docs/development.md`.

## 3. Cities

Fit metrics from `docs/calibration.md` (pkm method `centroid`). Pathway: passenger-km shares per mode group
(car, PT, active) of the ABM light reference and all-measures scenarios in 2030, 2040, 2050; effects: change of
the car-driver pkm share by each single measure in 2040.

| City | Sub-models | Calibration targets | Fit | Sources |
|---|---|---|---|---|
| Tallinn | microclimate, mobility, energy demand, energy supply | ABM light base year, pathway shares, 9 single measures; MAED-City direct CO2 2019; district heat fossil-free by 2040; BAU stability 2019-2023; PALM-4U hot-day temperatures; D3.3 CDD reductions | base year exact; pathway RMSE 1.02 pp, MAPE 3.38 %, max 1.68 pp; effects RMSE 1.01 pp, max 3.71 pp; direct CO2 901.1 kt (target 901); BAU drift 0.28 pp; PALM-4U Tmax/Tmin max error 0.051 K (corrected record, Zenodo 10.5281/zenodo.25017130); CDD reductions 0.34 / 0.87 / 1.39 % against 0.8 / 1.0 / 1.2 % (2030 / 2040 / 2050) | D3.3, D2.4, D1.3, PALM-4U (Zenodo 10.5281/zenodo.18256265) |
| Naples | mobility, energy demand, energy supply (flooding and microclimate optional) | ABM light base year, pathway shares, single measures | base year exact; pathway RMSE 1.54 pp, MAPE 3.66 %, max 2.81 pp; effects RMSE 0.47 pp, max 0.72 pp | D3.4a, D1.3 |
| South Westphalia | mobility, energy demand, energy supply, land use (heat-health optional) | ABM light base year, pathway and reference shares, single measures; MAED-City passenger transport energy 2019; CLUMondo carbon sink | base year within 0.10 pp; pathway RMSE 1.70 pp, MAPE 3.79 %, max 3.99 pp; effects RMSE 1.22 pp, max 2.44 pp (PT travel time: model -2.82 pp against -0.38 pp; road pricing -1.34 pp against -3.16 pp) | D3.5, D1.3, Zenodo 10.5281/zenodo.18412628 |
| Granollers (transfer) | mobility, energy demand, energy supply (flooding and microclimate optional) | measures of the KNOWING pathway figure; mode choice transferred from Tallinn (0.73) and Naples (0.27), D56: logit scale 0.1922, adjustment 0.5 (donor values after the adjustment-rate decision of 11 December 2026), lever factors fitted to the transferred single-measure effects; reference: 2019 energy intensity per inhabitant (`bau_growth` 0.78 %/a), EV fleet share of 2019 (0.2 %); v8 checkpoints (`granollers_integrated_model.py`) as comparison | 2019 within 3 % of v8 (car fossil +2.5 %, PT +2.9 %, active +0.5 %, electricity emissions +0.3 %); after 2019 the v8 trajectories are not reached (strict `xfail`): 2030 car fossil +27.9 %, PT +86.3 %, active -21.2 %; 2050 car fossil +571 %, PT +21.3 %, active -42.7 %, electricity emissions -54.0 % | D3.4b, D1.3, D55, D56, HEATCO |

Superseded targets, kept as strict `xfail`: Tallinn car share 20 % in 2050 (model 27.9 %, ABM light all measures
29.87 %), Naples 35 % (model 38.9 %, ABM light 38.10 %).

## 4. Port verification

Against the Vensim models published on Zenodo (`docs/port_verification.md`, `scripts/port_verification.py`):

- The repository `.mdl` files are identical to the published ones (now also land use `LULC_Submodel_012026.mdl` and
  energy demand `Knowing_Energy_submodel_simplified_fin.mdl`); every number of the data files rebuilt from the
  repository inputs is in the published `.vdfx` data sets (104/104 energy supply, 608/608 microclimate, 86/86
  mobility); `LULC_SWF_CLUMondo.xlsx` is byte-identical to the published land use table.
- PySD 3.15.0 runs none of the published models: mobility fails at translation (`TR ShorterTrips`), energy supply
  and microclimate at initialisation (Vensim data sets). PySD-compatible copies (data from CSV, `GET DATA AT TIME`
  replaced by its value, `TR ShorterTrips` split in two) run for energy supply and microclimate. Land use fails
  at initialisation (a line break inside a quoted cell reference) and runs once it is removed; energy demand runs as
  published.
- Microclimate (Python lambda in both): sealed area identical; building volume identical in the PALM-4U years,
  between them at most 6.2 % in the feature and 0.0004 K; trees differ by design (Vensim keeps the 2019 stock, the
  port follows PALM-4U, D60: 0.004 to 0.010 K in 2050).
- Energy supply (Tallinn): installed PV and heat from biomass, waste, gas, oil and heat pumps identical (relative
  difference below 1e-9); electric boilers 38.6 GWh (port) against 76.8 GWh (Vensim) in 2050, because Vensim adds
  the scheduled output to a gap computed without it (fixed in `556e322`); PV generation 110.3 against 97.5 GWh
  (yield of 2019 against the yield of each year); fossil power 0 against 1.15 GWh (phase-out after 10 years
  against a decaying stock).
- Energy demand (each city's CETS table in the published model against `energy_demand.py`, PI = 1): households,
  industry sectors and freight identical in Tallinn and South Westphalia; services differ in Tallinn by up to
  26.2 GWh (Vensim reads the sector total, the port sums the carrier rows, which add up to less in the Tallinn
  table), in South Westphalia by 0.001 GWh.
- Land use (South Westphalia, all measures, gradual afforestation; kt CO2 per year): baseline, backlanes and mixed
  forest identical; afforestation identical from 2025 (Vensim also counts the 2024 CLUMondo step, -1,135.0 kt);
  wind land loss (CLUMondo wind series minus the avoided grid emissions) within 33.9 kt per year of the one-off
  profile from 2025 (sum 2025-2050 -3,819.4 against -3,794.1 kt); the direct-and-edge profile of the configuration
  gives -81.2 against -265.3 kt in 2030. Vensim counts the six turbines of 2024 (-521.3 kt), the port turbines above
  2024.
- Energy supply (South Westphalia): not comparable; the published model has no wind or hydro power.
- IESopt results (Zenodo 10.5281/zenodo.17608699, 13 November 2025): the supply tables hold the yearly balances
  (base year and NY 2050) of Tallinn 52/52, Naples 27/29, South Westphalia 59/60 values; the differences are table
  conventions (Naples net export 2019, battery 2019) and the South Westphalia core electricity demand 2019 (D3.5
  Table 16), which the model does not read. The heat-wave scenario HW 2050 is not used; it is another weather year
  whose difference to NY 2050 falls mostly outside June to August (`docs/port_verification.md`).
- South Westphalia against IESopt NY 2050 at PI = 1: core electricity demand 17,586 GWh (MAED-City) against
  16,888 GWh, so the model imports 620 GWh net where IESopt exports 221 GWh net; hydrogen demand 1,050 against
  1,662 GWh (only the ratio enters the electrolysis). The fossil part of the waste CHP is not counted in South
  Westphalia (decision of Martin Zach, 9 December 2026); with the Tallinn factor (379 t/GWh) it would add 156.5 kt
  in 2019 and 243.7 kt at PI = 1 in 2050 (`docs/calibration.md`).
- Mobility: not compared; needs `mob_cal_all_measures.xlsx` and a Vensim-equivalent configuration (issue #5).
- The published energy demand table `EN_MEADCityInput.xlsx` (10.5281/zenodo.18421578) differs from the repository
  in 4 of 21 rows: freight electricity / other split (2050: 43.4 / 8.7 GWh here, 73.5 / -21.4 GWh published, same
  sum) and two refurbishment rows. The repository table is the correct one (Martin Zach, 5 December 2026); version 1.1
  of the Zenodo record (10.5281/zenodo.24859756) publishes it. The negative "other" row stays open (issue #6).

## 5. Levers

`tests/test_levers.py`, `docs/levers.md`: 10 mobility, 5 energy-demand and 6 supply levers and 3 land-use measures
in 4 cities.

- At PI = 0 removing any lever changes no output (96 cases).
- At PI = 1 removing a lever moves its indicator in the expected direction in every city where the lever is
  active (car-driver pkm share up for the mobility levers, final energy up for distance, emissions up for EV,
  demand and supply groups, emissions down for electrolysis, land sink down for the land-use measures; the supply group `other`, which mixes fossil and
  renewable plants, has no fixed direction outside Granollers); 27 city-lever pairs are inactive, each with its
  reason (for instance no area toll in Granollers and South Westphalia, street greening only in Granollers and
  there with factor 0, no car-occupancy or distance measure in Granollers, land use only in South Westphalia,
  electrolysis in South Westphalia following the hydrogen demand).
- Granollers: BAU 249.1 kt and PI = 1 33.0 kt in 2050 (gap 216.1 kt; before the recalibration 47.0 and 33.0 kt,
  when BAU and pathway shared the EV curve and the CETS building and industry rows). The gap 2050
  (emissions by contribution as in `scripts/make_paper_results.py`): building and industry fuels 127.3 kt, transport fuels 77.4 kt (EV share 0.2 %
  against 80 %, car-driver pkm share 58.1 % against 51.1 %), local gas CHP power 11.7 kt, grid import -0.4 kt.
  Removing the EV lever adds 42.4 kt in 2050 in Granollers and 99.8 kt in Tallinn.

## 6. Results table and golden files

Results (`README.md`, `docs/results_table.md`, `scripts/make_results_table.py`, pkm method `centroid`):

| City | Scenario | Emissions 2019 (kt CO2) | 2030 | 2050 | Change 2019-2050 | Cumulative 2019-2050 (Mt CO2) | Final energy 2050 (GWh) |
|---|---|---:|---:|---:|---:|---:|---:|
| Tallinn | BAU (PI = 0) | 2607.9 | 1416.3 | 1017.8 | -61 % | 47.82 | 9,439 |
| Tallinn | PI = 1 | 2607.9 | 1167.8 | 144.4 | -94 % | 34.93 | 6,893 |
| Granollers | BAU (PI = 0) | 311.9 | 254.6 | 249.1 | -20 % | 8.47 | 1,731 |
| Granollers | PI = 1 | 311.9 | 190.6 | 33.0 | -89 % | 5.22 | 1,349 |
| Naples | BAU (PI = 0) | 2432.5 | 2484.5 | 2350.1 | -3 % | 78.11 | 8,807 |
| Naples | PI = 1 | 2432.5 | 1834.4 | 197.7 | -92 % | 46.10 | 5,965 |
| South Westphalia | BAU (PI = 0) | 10938.8 | 9827.6 | 8423.4 | -23 % | 308.81 | 49,526 |
| South Westphalia | PI = 1 | 10938.8 | 6400.8 | 202.7 | -98 % | 157.27 | 30,571 |

South Westphalia land sink (`tests/golden/south_westphalia/*/land_use.csv`, kt CO2 per year, positive = removal,
reported apart from the emissions above):

| Scenario | 2019 | 2030 | 2050 | of which 2050: afforestation | backlanes | mixed forest | wind land |
|---|---:|---:|---:|---:|---:|---:|---:|
| BAU (PI = 0) | 6209.4 | 6791.3 | 6940.5 | 0 | 0 | 0 | 0 |
| PI = 1 | 6209.4 | 6686.8 | 7819.6 | 452.7 | 525.4 | 157.1 | -256.1 |

Golden-file changes since the handover (`CHANGELOG.md`):

- Baseline switched from `mode_specific` to `centroid` (decision of Martin Zach): `energy_demand.csv` and
  `energy_supply.csv` of all cities.
- South Westphalia recalibration: mobility, energy demand and supply; `land_use.csv` added. Emissions 2019 / 2030 /
  2050 at PI = 1: 10528.6 / 6223.2 / 211.4 before, 10938.8 / 6408.2 / 208.5 after the recalibration, 10938.8 /
  6395.7 / 202.0 after the road-pricing refit (factor 0.01 -> 10.5), 10938.8 / 6393.7 / 201.5 after the cycling
  refit (factor 0.01 -> 0.273, issue #8), 10938.8 / 6400.8 / 202.7 with the adjustment rate 0.5 (below).
- Adjustment rate of the mode choice at most 0.5 (author decision of 11 December 2026, `docs/smoothing.md`):
  Tallinn and South Westphalia with the adjustment rate alone, Naples with the joint refit; mobility, energy demand
  and supply of these three cities at PI = 0 and 1. Emissions 2050 at PI = 1: Tallinn 144.1 -> 144.4 kt, Naples
  198.1 -> 197.7 kt, South Westphalia 201.5 -> 202.7 kt.
- Granollers transfer rerun with these donor values (logit scale 0.1841 -> 0.1922, adjustment 0.7789 -> 0.5, lever
  factors refitted): mobility, energy demand and supply at PI = 1. Emissions 2050 at PI = 1 33.2 -> 33.0 kt.
- Granollers recalibration (pathway-figure measures, own reference): PI = 0 and PI = 1. Emissions 2050: BAU 47.0 ->
  249.1 kt, PI = 1 33.0 -> 33.2 kt.
- Tallinn microclimate refitted to the corrected PALM-4U record: `tmax`, `tmax_features`, `dT_mean` (PI 0 and 1, up
  to 0.032 K).
- BAU household cooling from the MAED-City BAU (`bau_row_ratio` 1.267 / 1.556 / 1.000 for Tallinn / Naples / South
  Westphalia): BAU cooling 2050 0.30 -> 0.49, 25.6 -> 49.8, 7.1 -> 12.0 GWh; BAU emissions 2050 +0.00 / +0.24 /
  +0.05 kt. PI = 1 unchanged.
- New columns without changes to existing values: `power_wind`, `ED_CoreH2Demand`, `ED_CoreH2Demand_cets`,
  `car_driver_share`.

## 7. Paper data (`paper/`, regenerated at `4b0613e`)

Changes against the previous generation (`57f9216`):

- Fig. 4 (`fig4_tallinn_microclimate.csv`): Tmax change 2050 against 2019 -0.076 K at PI = 1 (before -0.086 K),
  of which sealed area -0.035, building height -0.035, young trees -0.004, mature trees -0.002 K; BAU -0.035 K
  (building height only). Tmin unchanged: -0.165 K at PI = 1, -0.069 K BAU.
- Fig. 6 (`fig6_tallinn_*.csv`) and `emissions_naples.csv`, `emissions_south_westphalia.csv`: BAU household cooling
  (all three) and the South Westphalia road-pricing refit.
- Fig. 8b (`fig8b_granollers_car_share.csv`): the current Granollers configuration. Car-driver pkm share 2050:
  BAU 58.1 % (constant from 2019; before 59.1 %), PI = 1 51.1 % (before 50.1 %; 51.6 % with the donor values before the
  adjustment-rate decision); with Tallinn's mode-choice parameters BAU 58.1 %, PI = 1 51.8 % (before 61.1 % and 50.1 %).

## 8. Optional modules (off in the results above)

Switched on with `dataclasses.replace(<CITY>, flooding=..., microclimate=...)`; details in `docs/flooding.md`,
`docs/microclimate_naples.md`, `docs/microclimate_granollers.md`.

- Flooding, Naples (`NAPLES_FLOODING`): port of the Simile flooding sub-model (Zenodo 10.5281/zenodo.18419877; issue
  #2) with the pluvial calibration of D2.4 on the city area, coupled to the SFINCS results (Zenodo
  10.5281/zenodo.17689560). SFINCS flooded area, baseline: 8.00 km² without measures, 7.88 km² with the SECAP
  infiltration areas (-1.6 %), 6.52 km² as sponge city (-18.5 %); the coupling gives 6.58 km² with full sponge-city
  uptake. The SFINCS scenarios are one rain event per SSP, so the trend comes from the climate driver.
- Flood risk, Granollers (`GRANOLLERS_FLOODING`, risk-table mode): InfoWorks ICM runs of D3.4b (Zenodo
  10.5281/zenodo.18232841, 10.5281/zenodo.18233312), return periods 10, 100, 500 years. Expected annual damage
  (million EUR per year, without / with Conecta Congost Natura): reanalysis 2000-2020 1.89 / 1.45, SSP1-2.6 2080s
  1.18 / 0.95, SSP5-8.5 2080s 7.53 / 7.23; annual path (PI 0 / PI 1) 2030 3.39 / 2.99, 2050 4.90 / 4.53.
- Microclimate, Naples (`NAPLES_MICROCLIMATE`, PALM-4U SECAP greening run, Zenodo 10.5281/zenodo.18329617): tmin
  0.078 K and tmax 0.011 K per pp of sealed area; full uptake at PI = 1 gives tmin -0.18 K, tmax -0.025 K and CDD
  -3.4 % (2050: 610 -> 589.5).
- Microclimate, Granollers (`GRANOLLERS_MICROCLIMATE`, Zenodo 10.5281/zenodo.18328226): tmin 0.0167 K per pp
  (placebo test), tmax 0; the pathway unsealing (26,880 m² by 2030) gives tmin -0.003 K and CDD -0.05 %.
- Heat-health, South Westphalia (`SOUTH_WESTPHALIA_HEAT_HEALTH`): ISIMIP3b climate driver, `climate_shift_k`
  0.8 K; not calibrated (issue #4).
- IESopt weather years (`outputs/iesopt_*.csv`, `docs/handover_dashboard_iesopt.md`): shown in the dashboard as
  weather-year variability of the 2050 energy system, not coupled to the model.

## 9. Open items and TODOs for Martin

GitHub issues of martnzach-wq/KNOWING-integrated-SD-model (#1 is the earlier regsim review):

| Issue | Item |
|---|---|
| #2 | Naples flooding: ported and coupled as an optional module (section 8); issue still open |
| #3 | South Westphalia land use: ported from the CLUMondo results and verified against Vensim (section 4); forest calamity part not ported |
| #4 | Heat-health calibration |
| #5 | Mobility port verification: `mob_cal_all_measures.xlsx` and a Vensim-equivalent configuration |
| #6 | Energy demand inputs: negative Tallinn freight "other" row, industry carriers below total (published table: resolved) |
| #7 | Provenance gaps (10 parameters whose source names a TODO, `docs/calibration.md`) and the decision log D32-D60 |
| #8 | Lever factors on the fit bounds (Naples cycling 100, now 3.958 from the refit with the adjustment rate at most 0.5; South Westphalia parking 100, car passenger 0.01; South Westphalia cycling refitted to 0.273) |
| #9 | Parameters without effect under the logit mode choice |
| #10 | Review record of the AI-assisted work |
| #11 | Consortium Agreement and Data Management Plan check |
| #12 | Release v1.0.0 and Zenodo archive |
| #13 | Fig. 8b: whether to show a recalibrated Granollers variant (decision open, section 10) |

Also open: the question to the IESopt team about the climate run behind the weather years.

## 10. Fig. 8b: recalibrated variant (decision open)

`scripts/fit_granollers.py` fits the Granollers logit scale, adjustment and lever factors to the v8 mobility
checkpoints (`paper/granollers_recalibration.csv`, `docs/calibration.md`, refitted after the Granollers
recalibration):

- `free` (lever factors 0.01 to 100): sum of squared log errors 1.715 (transfer 5.818). Off by up to +95 % (active
  modes 2050), +52 % (PT 2025) and +37 % (car fossil 2050). Car-driver pkm share at PI = 1 51.8 % in 2030 and
  11.8 % in 2050 (driver + passenger 60.1 % and 13.7 %).
- `band` (0.27 to 3.5 times the transferred factors, D56): sum 1.877. Off by up to +121 % (active modes 2050),
  +71 % (PT 2030) and +27 % (car fossil 2030, 2050); logit scale on its upper bound 2. Car-driver share at PI = 1
  56.9 % in 2030 and 11.3 % in 2050.
- Transfer (`GRANOLLERS`, Fig. 8b now): car-driver share at PI = 1 51.1 % in 2050
  (`paper/fig8b_granollers_car_share.csv`).

Neither fit reproduces the v8 trajectories. The v8 pathway (car fossil -97 %, PT -42 % by 2030 and back above
2019 by 2050, active modes +113 %, 2019-2050) comes from the pairwise-flow model of `granollers_integrated_model.py`
(street greening utility and car-occupancy measures that the pathway figure does not contain) and is not within
reach of the logit mode choice. Neither fit is in a configuration or in Fig. 8b.
