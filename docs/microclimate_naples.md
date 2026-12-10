# Naples microclimate

`NAPLES_MICROCLIMATE` in `city_config.py` is an optional configuration of the microclimate submodel. It is off by default and switched on with `dataclasses.replace(NAPLES, microclimate=NAPLES_MICROCLIMATE)`, together with `NAPLES_FLOODING`.

## Source

PALM-4U Input and Output Data for the Naples Domain, Zenodo 10.5281/zenodo.18329617 (KNOWING D3.4 section 5.3, GeoSphere Austria).

- **Setup:** one hot summer day (3/4 August 2013, initialised 06 UTC), 10 m grid, 12 x 9 km domain (EPSG:32633, origin 432500 E, 4518000 N).
- **Runs:** three, with hourly mean 2 m air temperature.

| Run | Static driver | Use |
|---|---|---|
| Reference_scenario | current state | 2019 |
| Future_scenario1 | identical to the reference | turbulent noise |
| Future_scenario2 | SECAP greening areas: paved cells replaced by shrubs (vegetation type 16) | greening effect |

`scripts/build_naples_microclimate.py` reduces the runs to `mc4_cal_naples.csv` (format of `mc4_cal_tallinn.csv`).

- **Class:** one, the land of the municipality (GISCO LAU 2021, IT_063049) inside the domain: 7,420 ha, 62 % of the city.
- **Temperatures:** tmax is the maximum over 12-17 h local time and tmin the minimum over 4-7 h local time. Both are means over open land cells (no buildings, no water).
- **Greening effect:** the change within 300 m of a greened cell. Beyond 300 m the greening run differs from the reference by noise only, the same as the noise run.
- **Greened area:** 268.6 ha of paving. Another 87 ha of changed cells lie under buildings and do not act.

## Results

| | Reference | Greening | Change | Noise run | Per pp sealed |
|---|---:|---:|---:|---:|---:|
| Sealed area (% of land) | 69.02 | 65.40 | -3.62 pp | | |
| tmax (°C) | 35.63 | 35.59 | -0.040 K | +0.013 K | 0.011 K |
| tmin (°C) | 25.69 | 25.41 | -0.282 K | +0.001 K | 0.078 K |

Cooling by distance from the greened cells, greening minus noise run:

| Distance | tmax (K) | tmin (K) |
|---|---:|---:|
| greened cell | -0.78 | -5.5 |
| 10-30 m | -0.19 | -0.52 |
| 30-100 m | -0.06 | -0.19 |
| 100-300 m | -0.05 | -0.08 |
| beyond 300 m | about 0 | about 0 |

The coefficients per percentage point of sealed area are of the order of Tallinn's (0.024 K tmax, 0.043 K tmin after the raster scaling). The runs change neither trees nor buildings, so the Naples fit has no coefficient for them.

## Coupling

- **Uptake:** the greening is the SECAP measure of the SFINCS runs (D3.4 Table A-7). The unsealed area follows the uptake path of the flooding measure `secap_infiltration` and the PI: 268.6 ha x PI x uptake(t), complete by 2030 in the pathway. One lever therefore acts on flood storage and on the hot-day temperature.
- **Placement:** all greening areas lie inside the PALM domain [A]. On the whole city (11,917 ha) the sealed area falls by 2.25 pp.
- **CDD:** the CDD of MAED-City (326 -> 610) contain no measure effect [A], so the cooling applies on top (`cdd_includes_pathway = False`). Relative CDD change per K of city-average cooling: 0.335. Source: ISIMIP3b daily mean temperature 2005-2020 at 40.85 N, 14.27 E, CDD base 22 °C (296-323 CDD, against 326 in MAED-City), mean of five GCMs (0.32-0.35).

Full uptake at PI 1 gives the following changes:

| Quantity | Change |
|---|---:|
| City tmax | -0.025 K |
| City tmin | -0.18 K |
| City-average cooling (mean of tmax and tmin) | -0.10 K |
| CDD (from 2030) | -3.4 % (2050: 610 -> 589.5) |

## Open points

- **Trees and building heights:** the Naples runs give no evidence for them.
- **Cell conversion:** whole 10 m cells were converted, which D3.4 notes may overstate vegetation in narrow streets.
- **Second scenario:** the archive README names two greening scenarios, but Future_scenario1 has the static driver of the reference.
