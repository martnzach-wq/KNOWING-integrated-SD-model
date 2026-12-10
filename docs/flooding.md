# Flooding sub-model (Naples)

## Sources

| Source | Content |
|---|---|
| KNOWING SD Modelling Framework: Flooding sub-model v1.0, Zenodo 10.5281/zenodo.18419877 (CC BY 4.0) | Simile 7.2 model (`Flood sub-model v.1.sml`), example event (`water inputs - example data.csv`) |
| KNOWING SFINCS Modelling Results Naples, Zenodo 10.5281/zenodo.17689560 (CC BY 4.0) | 18 maximum-depth rasters (30 m) of the Gulf of Naples: baseline, SSP2-4.5 and SSP5-8.5 for 2050 and 2100 (SSP5-8.5 2100 also with high-end sea-level rise), each without measures, with the SECAP infiltration areas and as sponge city |
| GISCO LAU 2021, IT_063049 | municipal boundary of Naples (118.4 km²) |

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

SSP2-4.5 floods less than the baseline (2050: -9.9 %); the baseline combines the peak rain and peak surge of
1980-2015, and the design events of the scenarios are described in D3.4 only.

## Coupling to the integrated model

Each year one design event: the reference event scaled by the climate driver (`rain_scale`, the change of the
annual maximum 3-day precipitation of a climate member against 2019) and lifted by `sea_level_rise_m`; the land
cover follows the levers (`depaving`, `permeable_grey`, `tank_m3_per_ha`, `roof_mm`, `drainage_maintenance`). City
indicators scale the SFINCS areas of the reference state with the ratio of the peak depths:
area(y) = area_ref × (peak(y) / peak_ref) ^ elasticity (`run_flooding`). The sub-model is off unless a city sets
`CityConfig.flooding`.
