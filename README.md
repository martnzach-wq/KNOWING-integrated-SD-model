# KNOWING integrated SD model

Integrated System Dynamics (SD) model of urban and regional climate-mitigation pathways, developed in Work
Package 2 of the Horizon Europe project [KNOWING](https://knowing-climate.eu/) (Grant Agreement No. 101056841).
One code base runs the KNOWING demonstrators Tallinn, Naples and South Westphalia and the transfer case
Granollers; the city is selected by its configuration only. The sub-models are cross-calibrated against the
domain models of the demonstrators: ABM light (transport), MAED-City (energy demand), IESopt (energy supply)
and PALM-4U (urban microclimate).

Python is the main implementation. The Vensim models in this repository (`*.mdl`) are the verified reference
from which the Python sub-models were ported (see [Relation to the Vensim models](#relation-to-the-vensim-models)).

## Model structure

Annual time step, 2019 to 2050, explicit (Euler) integration. Coupling order:

1. **Microclimate** (`microclimate.py`, from `Submodel_MicroClimate_v4.mdl`): urban features per land-cover class
   (sealed area, building volume, young and mature trees) set the hot-day air temperature; the city-average
   cooling modifies the cooling degree days (CDD) of the MAED-City pathway. Calibrated on PALM-4U for Tallinn;
   Naples and Granollers have optional configurations from their PALM-4U runs (`NAPLES_MICROCLIMATE`,
   `GRANOLLERS_MICROCLIMATE`, off by default, docs/microclimate_naples.md, docs/microclimate_granollers.md); the
   other cities use the MAED-City CDD trajectory (or a constant CDD) only.
2. **Mobility** (`mobility.py`, from `Submodel_Mobility_v10.mdl`): trips per mode (car, car passenger, public
   transport, bicycle, walk), trip-length class, zone (internal, origin-destination) and behavioural coping type
   (D1.3). Mode change is driven by the generalised cost (cost, travel time x value of time, attractiveness),
   either as the pairwise flows of the Vensim model or as partial adjustment to a pivot-point logit. Outputs:
   passenger distances per resident, modal split and EV fleet share. The CDD act on active modes and public
   transport.
3. **Energy demand** (`energy_demand.py`): final energy per sector and carrier from the MAED-City CETS table
   (`EN_MEADCityInput*.xlsx`); passenger car and public transport energy are recomputed from the mobility output;
   household cooling scales with the CDD of the run.
4. **Energy supply** (`energy_supply.py`, from `Submodel_EnergySupply_v4.mdl`): local generation and district
   heat from the IESopt capacities (`Supply_Data_*.xlsx`), net grid import, and CO2 emissions in five parts
   (transport fuels, building and industry fuels, local fossil power, grid import, fossil district heat).

Optional: **heat-health** (`heat_health.py`, heat-attributable deaths from a climate driver, canopy microclimate
and age-specific exposure-response curves). No demonstrator configuration sets it, so it does not affect the
results below. South Westphalia has a ready configuration, `SOUTH_WESTPHALIA_HEAT_HEALTH` (switch on with
`dataclasses.replace(SOUTH_WESTPHALIA, heat_health=SOUTH_WESTPHALIA_HEAT_HEALTH)`): exposure-response of region
Central (NRW) from Winklmayr et al. (2022), population and deaths of the five districts (IT.NRW), no microclimate,
ISIMIP3b climate driver (`scripts/build_swf_heat_health.py`, sources in `data/heat_health_swf/sources/`).

The scenario is set by the policy intensity PI (0 = business as usual, BAU; 1 = full KNOWING pathway). Every
lever follows its own policy series (keyframes 2019, 2030, 2040, 2050 in `city_config.py`) scaled by PI.

## Demonstrators and calibration

| City | Sub-models | Calibration targets | Sources |
|---|---|---|---|
| Tallinn | microclimate, mobility, energy demand, energy supply | ABM light pathway pkm shares and single-measure effects; MAED-City direct CO2 2019 (901 kt); PALM-4U scenario temperatures; district heat fossil-free by 2040 | D2.4, D3.3, D1.3 |
| Naples | mobility, energy demand, energy supply | ABM light pathway pkm shares and single-measure effects | D3.4a, D1.3 |
| South Westphalia | mobility, energy demand, energy supply, land use | ABM light pathway pkm shares and single-measure effects; MAED-City passenger transport energy 2019 (14,661 GWh); CLUMondo carbon sink | D3.5, D1.3 |
| Granollers | mobility, energy demand, energy supply | measures of the KNOWING pathway figure; mode-choice scale and lever factors transferred from Tallinn and Naples; v8 model checkpoints as comparison | D3.4b, D1.3 |

Targets, tolerances, achieved values and fit metrics: [`docs/calibration.md`](docs/calibration.md), checked by
`tests/test_calibration_targets.py`. Source of every city parameter: [`docs/data_provenance.csv`](docs/data_provenance.csv).

## Installation

Tested with Python 3.11 and 3.13 (lower bounds of the dependencies checked with Python 3.11, numpy 1.24,
pandas 2.0, openpyxl 3.1, matplotlib 3.7).

```bash
python -m pip install -r requirements.txt
```

For the tests: `python -m pip install -r requirements-dev.txt`.

## Running

```bash
python scripts/run_model.py --city tallinn --pi 1 --out outputs/tallinn_pi1
```

`--city` is one of `tallinn`, `granollers`, `naples`, `south_westphalia`; `--pi` is the policy intensity;
`--pkm-method` selects the trip lengths for transport energy: `centroid` (default; the ABM light trip lengths per
zone, class and mode where a city has them, the basis of the calibration) or `mode_specific`. The
script writes `microclimate.csv`, `mobility.csv`, `energy_demand.csv` and `energy_supply.csv` (rows = years).
From Python:

```python
import sys; sys.path.insert(0, "scripts")
from run_model import run
frames = run("naples", pi=1.0)  # dict of pandas DataFrames, one per sub-model
```

### Scenario and lever configuration

All parameters are in `city_config.py` (one `CityConfig` per city). Single levers are varied without editing
the policy series:

- `MobilityConfig.lever_pi`: multiple of each mobility lever's intensity (PI_x = PI x m), keys `capacity`,
  `parking`, `area_toll`, `road_pricing`, `cycling`, `pt_traveltime`, `distance`, `car_passenger`, `ev`,
  `street_green`; missing keys = 1.
- `EnergyDemandConfig.lever_split`: splits the change of an energy-demand group into a volume part and a
  carrier-mix part, each with its own multiple (`{"households": {"volume": 1.0, "mix": 0.0}}`).
- `EnergyDemandConfig.policy_energy`, `EnergySupplyConfig.policy_supply`: intensity series of the energy-demand
  and supply groups.

`config.json` belongs to the standalone Granollers v8 script `granollers_integrated_model.py` (policy switches
and PV target of that script); the generic model does not read it.

External city configurations (for instance cities with non-public data) are loaded from the Python files listed
in the environment variable `KNOWING_CITY_CONFIGS`.

## Tests

```bash
python -m pytest
```

- `tests/test_regression.py`: all cities at PI = 0 and PI = 1 reproduce `tests/golden/` (relative tolerance
  1e-9). A deliberate change of model behaviour regenerates the golden files with `scripts/update_golden.py`
  in the same commit and is explained in `CHANGELOG.md`.
- `tests/test_calibration_targets.py`: calibration targets per city.
- `tests/test_levers.py`: every lever is neutral in BAU and acts in the expected direction at PI = 1
  (`docs/levers.md`).
- `tests/test_port_verification.py`: the published Vensim models run with PySD against the port
  (`docs/port_verification.md`; needs PySD from `requirements-dev.txt`, skipped otherwise).
- `tests/test_behaviour_responses.py`: the decoded behaviour table (84 rows, response probabilities add up to 1).
- Unit tests of the energy-demand climate response, heat-health, microclimate development and lever multiples.

The tests run on every push (GitHub Actions, `.github/workflows/tests.yml`).

## Results

<!-- results-table:start -->
| City | Scenario | Emissions 2019 (kt CO2) | 2030 | 2050 | Change 2019-2050 | Cumulative 2019-2050 (Mt CO2) | Final energy 2050 (GWh) |
|---|---|---:|---:|---:|---:|---:|---:|
| Tallinn | BAU (PI = 0) | 2607.9 | 1416.3 | 1017.8 | -61 % | 47.82 | 9,439 |
| Tallinn | PI = 1 | 2607.9 | 1167.8 | 144.4 | -94 % | 34.93 | 6,893 |
| Granollers | BAU (PI = 0) | 311.9 | 254.6 | 249.1 | -20 % | 8.47 | 1,731 |
| Granollers | PI = 1 | 311.9 | 190.6 | 33.2 | -89 % | 5.22 | 1,350 |
| Naples | BAU (PI = 0) | 2432.5 | 2484.5 | 2350.1 | -3 % | 78.11 | 8,807 |
| Naples | PI = 1 | 2432.5 | 1834.4 | 197.7 | -92 % | 46.10 | 5,965 |
| South Westphalia | BAU (PI = 0) | 10938.8 | 9827.6 | 8423.4 | -23 % | 308.81 | 49,526 |
| South Westphalia | PI = 1 | 10938.8 | 6400.8 | 202.7 | -98 % | 157.27 | 30,571 |

Generated by `scripts/make_results_table.py` (pkm method `centroid`; identical to the golden files in `tests/golden/`). Emissions: direct combustion in transport and buildings, local fossil power, grid import and fossil district heat (`energy_supply.py`).
<!-- results-table:end -->

## Relation to the Vensim models

The Python sub-models are ports of the published Vensim sub-models of the KNOWING SD modelling framework (Zenodo,
KNOWING community): Transport `Submodel_Mobility_v10.mdl`
([10.5281/zenodo.18420489](https://doi.org/10.5281/zenodo.18420489)), Energy supply
`Submodel_EnergySupply_v4.mdl` ([10.5281/zenodo.18421633](https://doi.org/10.5281/zenodo.18421633)),
Microclimate `Submodel_MicroClimate_v4.mdl` ([10.5281/zenodo.18420254](https://doi.org/10.5281/zenodo.18420254)),
Land use `LULC_Submodel_012026.mdl` ([10.5281/zenodo.18412628](https://doi.org/10.5281/zenodo.18412628); South
Westphalia, ported from its CLUMondo results) and Energy demand `Knowing_Energy_submodel_simplified_fin.mdl`
([10.5281/zenodo.18421578](https://doi.org/10.5281/zenodo.18421578); followed through its MAED-City input table).
The other published sub-models are not ported: Behaviour ([10.5281/zenodo.18421708](https://doi.org/10.5281/zenodo.18421708);
its coping types enter the mobility sub-model; its data set `Responses.vdfx` as a readable table in
`behaviour_responses.csv`, decoded by `scripts/decode_responses_vdfx.py`), Flooding ([10.5281/zenodo.18419876](https://doi.org/10.5281/zenodo.18419876));
the Tallinn parent model is [10.5281/zenodo.18420699](https://doi.org/10.5281/zenodo.18420699). The port
verification (the published models run with PySD against the port, for Tallinn and South Westphalia) is in
[`docs/port_verification.md`](docs/port_verification.md), the deviations fixed while porting in
[`docs/development.md`](docs/development.md).

## Open items

- Naples flooding (Simile model, Zenodo 10.5281/zenodo.18419877) is ported in `flooding.py` and off by default; its
  scaling to the SFINCS results is being calibrated (docs/flooding.md). South Westphalia land use is ported from
  its CLUMondo results (`landuse.py`) and verified against the Vensim model; its forest calamity part is not ported
  (issue #3).
- Heat-health sub-model: South Westphalia uses the regional DLNM of Winklmayr et al.
  (2022), digitised from the published figure (no coefficient draws), on the weekly temperature of one Sauerland
  grid cell shifted by 0.8 K to the NRW area mean (`climate_shift_k`): about 49 heat deaths per year around 2024
  (MPI-ESM1-2-HR, SSP3-7.0; 40-81 over the GCMs).
- Granollers: the pathway-figure measures with the transferred mode choice stay above the v8 car checkpoints after
  2019 (car-driver pkm share 2050 about 51 % against 16 %; `docs/calibration.md`); the v8 model adds street
  greening and car-occupancy measures. Congost flooding enters as a risk table of the InfoWorks ICM runs
  (`GRANOLLERS_FLOODING`, off by default, docs/flooding.md): expected annual damage, not a hydraulic model.

## How to cite

See [`CITATION.cff`](CITATION.cff).

## Licence

Code and Vensim models: Apache License 2.0 (`LICENSE`). Data files (`*.xlsx`, `*.csv`, `abm_base_year/`):
CC BY 4.0. Copyright AIT Austrian Institute of Technology GmbH; see `NOTICE`.
