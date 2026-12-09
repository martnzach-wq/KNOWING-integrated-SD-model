# Sources of the South Westphalia heat-health inputs

| File | Content | Source |
|---|---|---|
| `winklmayr2022_central_digitised.json` | relative mortality rate against weekly mean temperature, region Central (NRW), 2012–2021, four age groups (<65, 65–74, 75–84, 85+), lags 0–3; digitised from the figure (pixel colour of the Central curve, axis calibration on the grid lines and ticks; read accuracy about ±0.01) | Winklmayr C, Muthers S, Niemann H, Mücke H-G, an der Heiden M (2022): Heat-related mortality in Germany from 1992 to 2021. Dtsch Arztebl Int 119: 451–7, eSupplement Figure 7; thresholds from eSupplement Table 2 |
| `swf_district_profiles.csv` | population 2018–2024 and by age band 31.12.2024, deaths 2018–2024, projection (base variant) 2024/2035/2050 of the five districts | IT.NRW Kommunalprofile (statistik.nrw, Landesdatenbank NRW, as of 15.01.2026) |
| `nrw_death_rates_2025.csv` | deaths per 1,000 residents by age and sex, NRW 2025 | statistik.nrw, Sterblichkeit nach Altersgruppen und Geschlecht |
| `nrw_population_age.csv` | NRW population 65–75 and 75+ on 31.12.2024; projection 65–80 and 80+ | statistik.nrw, Bevölkerung nach ausgewählten Altersgruppen; Bevölkerungsvorausberechnung |

## Climate driver

`../climate_driver.csv`: ISIMIP3b bias-adjusted climate input data (W5E5 v2.0), daily tas, tasmax and tasmin of the
grid cell at 51.1° N, 8.0° E, GCMs GFDL-ESM4, IPSL-CM6A-LR, MPI-ESM1-2-HR, MRI-ESM2-0 and UKESM1-0-LL, SSP1-2.6,
SSP3-7.0 and SSP5-8.5; 21-year window means. Lange, S. and Büchner, M. (2021), ISIMIP Repository,
<https://doi.org/10.48364/ISIMIP.842396.1>, CC BY 4.0. Point series fetched with `python -m knowing_dash.climate fetch`
(knowing-city-dashboards) and not committed.

`dwd_nrw_summer_tm.csv`: monthly area mean of the air temperature of North Rhine-Westphalia, June to August,
1881 onwards. Deutscher Wetterdienst, Climate Data Center, `regional_averages_DE/monthly/air_temperature_mean`
(<https://opendata.dwd.de/climate_environment/CDC/regional_averages_DE/>, as of 02.12.2026), CC BY 4.0. Used for
`climate_shift_k`: NRW minus the grid cell, June-August 1991-2014, 0.79 K.
