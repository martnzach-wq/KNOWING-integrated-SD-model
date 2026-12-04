# Changelog

All changes of model behaviour or of the golden files in `tests/golden/` are listed here with their reason.

## Unreleased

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
