# Flooding sub-model (Naples)

## Sources

| Source | Content |
|---|---|
| KNOWING SD Modelling Framework: Flooding sub-model v1.0, Zenodo 10.5281/zenodo.18419877 (CC BY 4.0) | Simile 7.2 model (`Flood sub-model v.1.sml`), example event (`water inputs - example data.csv`) |
| KNOWING SFINCS Modelling Results Naples, Zenodo 10.5281/zenodo.17689560 (CC BY 4.0) | 18 maximum-depth rasters (30 m) of the Gulf of Naples: baseline, SSP2-4.5 and SSP5-8.5 for 2050 and 2100 (SSP5-8.5 2100 also with high-end sea-level rise), each without measures, with the SECAP infiltration areas and as sponge city |
| GISCO LAU 2021, IT_063049 | municipal boundary of Naples (118.4 km²) |
| KNOWING D2.4, section 4.2.8 (Tables 8-12) | structure and the two calibrations of the flooding sub-model (pluvial, sea flood) |
| KNOWING D3.4, sections 4.3 and 5.2, Table A-9 | SFINCS forcing and scenario events for Naples; SD flooding runs on WRF events |

## Simile model

The model is a water balance of one area (73,312 m², 45 % permeable soil, 33 % grey surface, 22 % buildings) with
an hourly time unit (72 h, Euler, step 0.1). Stocks: surface water, ponded water, roofs, building tanks, drainage
system, surface soil, deep soil. Rain falls on roofs and on the surface; roofs drain through downpipes into the tanks
and overflow above their retention (2 mm) to the surface; surface water infiltrates into the permeable soil (and,
where grey areas are permeable, into the deep soil), enters the drainage system, runs off (slope) or ponds. Sea water
enters over the coast line above the coast height. Output: surface water depth over the unbuilt area.

Settings of the published file that switch parts of the model off:

| Parameter | Value | Effect |
|---|---|---|
| Coastline | 0 m | no sea inflow; the sea-level series of the SFINCS calibration scenarios is read but has no effect |
| drainage system maintenance | 0.75 × 0 = 0 | no drainage inflow or outflow |
| building tanks max capacity | 0 m³ | tanks overflow back to the roofs at once |
| permeable grey areas | 0 | no infiltration through grey areas |
| average downpipe flow | 0.00011 m per hour (0.11 mm/h) | roofs drain almost only by overflow, so tanks and roof retention barely act |
| surface soil permeability | 1.5 | above the declared range 0-1 |

The calibration table (`water inputs - Calibration scenarios - (sfincs data).csv`) is not published; the model file
keeps its sea-level column (219 values: three scenarios of 73 hours, maxima 1.71 / 2.22 / 2.42 m).

D2.4 calibrates the model twice (Tables 10 and 12): against the spatial mean of the SFINCS depth (dry cells
included) of the city for three synthetic rain events and two adaptation scenarios (pluvial), and against a coastal
sub-area for sea floods. Drainage maintenance is zero in both, since SFINCS has no sewer network.

| Parameter | Sea-flood calibration | Pluvial calibration | Published file |
|---|---|---|---|
| Simulation area | 73,312 m² | 119,888,166 m² | 73,312 m² |
| Permeable / grey / buildings | 0.195 / 0.56 / 0.255 | 0.45 / 0.33 / 0.22 | 0.45 / 0.33 / 0.22 |
| Slope; f; a | 0.02; 1.35; 0.22 | 0.15; 1.4; 0.01 | 0.15; 1.4; 0.01 |
| Coastline | 912 m | inactive | 0 m |

The published file combines the area of the sea-flood calibration with the pluvial parameters. The model is not
invariant to the area (runoff and ponding are not scaled with it): the example event peaks at 11.0 mm on 73,312 m²
and at 2.75 mm on the city area. The coupling uses the pluvial calibration on the city area.

## Port

`flooding.py` ports the model one to one (`simulate_event`), with the published values as defaults
(`EventParameters`). Peak depth of the example event (88.1 mm in 72 h): 0.01104 m (step 0.1; step 0.01:
0.01088 m). The plot saved in the Simile file shows 0.01024 m and a rain peak of 12.16 mm/h, while the input table
peaks at 12.44 mm/h, so the saved plot comes from another run; the port is checked against its structure and the
example event (`tests/test_flooding.py`).

Sensitivity of the peak depth (example event): depaving 0.1 -9.0 %, depaving 0.3 -23.3 %, all grey areas
permeable -7.5 %, drainage maintenance 0.75 -3.5 %, tanks 100 m³ -0.3 %, roof retention 20 mm -0.7 %, rain x 1.2
+18.9 %.

## SFINCS results within Naples

`scripts/build_naples_flooding.py` -> `data/flooding_naples/sfincs_naples.csv` (flooded area: cells with a maximum
depth of at least 0.05 m).

| Scenario | No measures (km²) | SECAP infiltration | Sponge city |
|---|---|---|---|
| baseline | 8.00 | 7.88 (-1.6 %) | 6.52 (-18.5 %) |
| SSP2-4.5 2050 | 7.21 | 7.04 (-2.3 %) | 5.52 (-23.5 %) |
| SSP2-4.5 2100 | 7.32 | 7.15 (-2.3 %) | 5.63 (-23.1 %) |
| SSP5-8.5 2050 | 11.44 | 11.33 (-0.9 %) | 10.17 (-11.1 %) |
| SSP5-8.5 2100 | 11.59 | 11.49 (-0.9 %) | 10.32 (-10.9 %) |
| SSP5-8.5 2100, high-end sea-level rise | 12.54 | 12.44 (-0.8 %) | 11.34 (-9.6 %) |

The spatial mean depth (volume over the municipal area) is 49 mm in the baseline, 72 mm for SSP5-8.5 2050 and 91 mm
with high-end sea-level rise.

D3.4 forces SFINCS with WRF precipitation (5 km) and GTSM tide and surge plus wave set-up. Each scenario uses one peak
rain event selected over 2015-2100, so 2050 and 2100 share the rain and differ only in sea-level rise (SSP2-4.5 0.20 /
0.51 m, SSP5-8.5 0.22 / 0.71 m, high-end 2.11 m). The SSP2-4.5 event rains less over Naples and more over Campania,
so SSP2-4.5 floods less than the baseline (2050: -9.9 %). The scenario contrast is thus one event per SSP, not a trend.
Table A-9 of D3.4 gives areas about 3 % larger (8.24 km² baseline) on its own boundary.

The SD flooding runs of D3.4 (section 5.2) use 59 WRF events above 50 mm/day (24 hindcast, 35 SSP5-8.5 after 2040):
peak depths stay below 3 cm and the sponge city has no significant effect. In the port on the city area, depaving all
grey surface lowers the peak by 7 %, against -18 % volume of the sponge city in SFINCS.

## Coupling to the integrated model

Each year one design event: the reference event scaled by the climate driver (`rain_scale`, the change of the
annual maximum 3-day precipitation of a climate member against 2019); the land cover follows the event levers
(`depaving`, `permeable_grey`, `tank_m3_per_ha`, `roof_mm`, `drainage_maintenance`). Two modes give the city
indicators (`run_flooding`):

- elasticity (default): area(y) = area_ref × (peak(y) / peak_ref) ^ elasticity;
- volume curve (`volume_ref_million_m3` set): V(y) = V_ref × peak(y) / peak_ref - PI × Σ uptake × storage; the flooded
  areas follow the SFINCS volume-area curve through the origin; sea-level rise adds area per metre.

Measure paths (event levers and uptake) are pathway paths and scale with the scenario PI: the event levers as value without the measure + PI × (path - that value). The scenario events of SFINCS are not used as a climate trend; the trend comes from the climate driver, and SFINCS
gives the city scale and the effect of its measures. The sub-model is off unless a city sets `CityConfig.flooding`.

### Decision: annual coupling (Python implementation)

D2.4 (section 4.2.8) describes the Simile model as an event model: hourly steps over single events or short
sequences of events (a few hours to several days), forced by WRF, wave models, design events or historical data, with
aggregated indicators "that can be used as inputs to the overall SD framework". Its experiments (D2.4 section 6.3, the
SD runs of D3.4 section 5.2) drive it with an ensemble of 59 WRF events above 50 mm/day in 11-day windows (24
hindcast, 35 SSP5-8.5 after 2040). D3.4a (section 5.2) uses the sub-model "with the sole purpose of representing the
functional dependencies between precipitation extremes and flood depth" on these events, and proposes to pass flood
risk to the SD model as a probability of occurrence times damage, since the probability "is a continuous and conserved
variable" (section 5.2.2; all events fall into the lowest damage class, so damage is set qualitatively to 0.2 now and
0.4 for future extremes). The integrated pathway of D3.4a (section 6) leaves coastal flooding out. Neither D2.4 nor
D3.4a sets an annual design event.

The annual coupling is therefore a decision of this implementation (paper Task G3, 18 December 2026): each year of the
integrated model runs one design event, the reference event scaled by `rain_scale`, and maps its volume to flooded
areas through the SFINCS volume-area curve (or the risk table of a domain model). Reason: the integrated model runs
in annual steps, and its pathways change land cover, measure uptake and climate from year to year; one design event
per year carries these changes into an annual indicator while the event model, its calibration and the SFINCS
scale stay as published. An event ensemble per year would add the spread of events but needs event series for each
climate member, which the climate driver does not provide.

### Naples (`NAPLES_FLOODING`)

| Item | Value | Basis |
|---|---|---|
| Event model | pluvial calibration on 119,888,166 m², drainage and sea inflow off | D2.4 Tables 10, 12 [T] |
| Design event | example event of the Zenodo file, 88.1 mm in 72 h | [T] |
| Reference volume | 5.796 million m³ (baseline, no measures) | SFINCS [D] |
| Volume-area curve | runs without measures, except high-end sea level (5 points, through the origin) | SFINCS [D] |
| Sponge city storage | 0.950 million m³ (mean of six scenarios, 0.89-1.04) | SFINCS [D] |
| SECAP infiltration storage | 0.073 million m³ (0.066-0.079) | SFINCS [D] |
| Area per metre of sea-level rise | 0.334 km² (≥ 0.05 m), 0.378 km² (≥ 0.3 m), 2050/2100 pairs | SFINCS [D] |
| Sea-level rise | 0.2 m by 2050 | D3.4, SSP2-4.5 [L] |
| Measure uptake (PI = 1) | PAESC infiltration areas complete by 2030, sponge city by 2050 | [A]; the KNOWING mitigation pathway has no flood measures |

Check against SFINCS: full sponge-city uptake gives 6.58 km² in the baseline (SFINCS 6.52 km²); rain × 1.2 raises
the event peak by 14.6 % and the area to 9.13 km². Damages (Table A-9 of D3.4) are not converted; the indicators
are flooded area, area deeper than 0.3 m and volume. Switch on with
`dataclasses.replace(NAPLES, flooding=NAPLES_FLOODING)`.

## Risk-table mode

With `risk_table_csv` set, the event model is not run. The table holds damage, flooded area and flood volume of a
domain model per climate, configuration and return period. Each year the state is the reference climate and
configuration, moved by the climate weight w(y) towards the future climate and by the uptake u_i(y) = PI × path of
each measure towards its configuration (the measure effect taken at the same w):

X(y) = (1 - w) X(c0, k0) + w X(c1, k0) + Σ_i u_i [(1 - w) ΔX_i(c0) + w ΔX_i(c1)],  ΔX_i(c) = X(c, k_i) - X(c, k0).

`risk_climate_future` is a climate code or a mix {code: share} with shares adding up to 1, e.g. for an emission
path between two modelled ones; X(c1, k) is then the share-weighted mean of the climates.

The expected annual damage integrates the damages over the exceedance probability 1/T: trapezoids between the
modelled return periods, and the damage of the rarest event for all rarer events. Events more frequent than the
shortest return period add nothing. Output columns: `flood_ead_million_eur`, and damage, flooded area and volume of
`risk_report_return_period` (`flood_damage_million_eur`, `flood_area_km2`, `flood_volume_million_m3`).

### Granollers (`GRANOLLERS_FLOODING`)

InfoWorks ICM 1D-2D runs of the Congost basin (D3.4b section 4.3.1), 10-hour design storms, return periods 10, 100
and 500 years. `scripts/build_granollers_flood_risk.py` builds `data/flood_risk_granollers/risk_table.csv`:

- damage is the sum of the direct damage per cadastral parcel (`E_<code>`, Zenodo 10.5281/zenodo.18232841);
- flooded area is the mesh area with a maximum depth of at least 0.10 m, and volume is the sum of depth × element
  area (Zenodo 10.5281/zenodo.18233312);
- the model domain covers 2.09 km² around the Congost (municipality 14.95 km²).

| Item | Value | Basis |
|---|---|---|
| Climates | r = reanalysis 2000-2020, b = SSP1-2.6 2080s, a = SSP5-8.5 2080s | D3.4b Table 1 [D] |
| Configurations | 1 = current land use and drainage, 2 = Conecta Congost Natura 2025 | D3.4b Table 1 [D] |
| Future climate | a (SSP5-8.5) | [A] |
| Climate weight | linear between the period centres 2010 (0) and 2085 (1); 2019 0.12, 2050 0.53 | [A] |
| Measure uptake (PI = 1) | Conecta Congost Natura (6.688 ha re-naturalised) complete by 2025 | D3.4b section 2 [L] |
| Damage prices | 2026, no exposure growth | [A] |

Configuration 3 of the Zenodo files is not described in D3.4b and is not used.

Expected annual damage per state (million EUR per year):

| Climate | Configuration 1 | Configuration 2 | Change |
|---|---|---|---|
| r (2000-2020) | 1.89 | 1.45 | -23 % |
| b (SSP1-2.6, 2080s) | 1.18 | 0.95 | -19 % |
| a (SSP5-8.5, 2080s) | 7.53 | 7.23 | -4 % |

Damage, area and volume of the 100-year event (configuration 1 / 2):

| Climate | Damage (million EUR) | Area ≥ 0.10 m (km²) | Volume (million m³) |
|---|---|---|---|
| r | 25.9 / 17.5 | 0.530 / 0.497 | 0.298 / 0.254 |
| b | 15.7 / 12.3 | 0.440 / 0.419 | 0.224 / 0.203 |
| a | 110.5 / 106.0 | 0.869 / 0.860 | 0.655 / 0.634 |

In the 10-year event, configuration 2 has slightly more damage and area than configuration 1 under r and b. The
SSP1-2.6 storms give less damage than the reanalysis storms, because D3.4b derives each climate's design storm from
its own IDF curve and hyetograph.

Annual path, expected annual damage in million EUR per year (PI 0 / PI 1): 2019 2.56 / 2.56, 2030 3.39 / 2.99,
2050 4.90 / 4.53. Switch on with `dataclasses.replace(GRANOLLERS, flooding=GRANOLLERS_FLOODING)`.
