# Facts for the paper session

State after the publication preparation of 4 December 2026, branch `claude/kind-cerf-g4pz6m`. Every number below
is taken from a generated file (`README.md` results table, `docs/calibration.md`, `docs/levers.md`,
`docs/port_verification.md`, `paper/`), each produced by a script in `scripts/`.

## 1. Commit

- Described state: `4e96b80` (paper results regenerated). The commits after it change documentation only.
- Model code (`city_config.py`, `mobility.py`, `energy_demand.py`, `energy_supply.py`, `microclimate.py`,
  `heat_health.py`) is identical to `dedef08`, the state checked by the handover. Not tagged; `v1.0.0` follows
  once the paper's numbers are final.
- Tests: 210 passed, 1 skipped (Vensim exports not available), 16 strict `xfail` (superseded targets, Granollers
  v8 trajectories); GitHub Actions (Python 3.11 and 3.13) green on the pushed commits.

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
| Tallinn | microclimate, mobility, energy demand, energy supply | ABM light base year, pathway shares, 9 single measures; MAED-City direct CO2 2019; district heat fossil-free by 2040; BAU stability 2019-2023; PALM-4U hot-day temperatures; D3.3 CDD reductions | base year exact; pathway RMSE 1.20 pp, MAPE 3.97 %, max 2.14 pp; effects RMSE 1.07 pp, max 3.88 pp; direct CO2 901.1 kt (target 901); BAU drift 0.34 pp; PALM-4U max error 0.049 K; CDD reductions 0.34 / 0.87 / 1.39 % against 0.8 / 1.0 / 1.2 % (2030 / 2040 / 2050) | D3.3, D2.4, D1.3, PALM-4U (Zenodo 18256266) |
| Naples | mobility, energy demand, energy supply | ABM light base year, pathway shares, single measures | base year exact; pathway RMSE 1.54 pp, MAPE 4.29 %, max 2.81 pp; effects RMSE 0.54 pp, max 0.88 pp | D3.4a, D1.3 |
| South Westphalia | mobility, energy demand, energy supply | ABM light base year, pathway shares, single measures | base year exact; pathway RMSE 2.59 pp, MAPE 7.87 %, max 4.77 pp; effects RMSE 1.77 pp, max 3.35 pp (road pricing: model 0.00 pp against -3.16 pp) | D3.5, D1.3 |
| Granollers (transfer) | mobility, energy demand, energy supply | v8 checkpoints (`granollers_integrated_model.py`); mode choice transferred from Tallinn (0.71) and Naples (0.29), D56 | 2019 within 3 % (car fossil +2.5 %, PT +2.9 %, active +0.5 %, electricity emissions +0.3 %); after 2019 outside the 9 % tolerance: 2030 car fossil +26.0 %, PT +95.0 %, active -21.1 %; 2050 car fossil +569 %, PT +26.8 %, active -45.9 %, electricity emissions -54.0 % | D3.4b, D1.3, HEATCO |

Superseded targets, kept as strict `xfail`: Tallinn car share 20 % in 2050 (model 27.9 %, ABM light all measures
29.87 %), Naples 35 % (model 38.9 %, ABM light 38.10 %).

## 4. Port verification

PySD 3.15.0 does not run any of the three Vensim models (`docs/port_verification.md`):

- `Submodel_Mobility_v10.mdl` fails at translation: `TR ShorterTrips` uses two positions of the dimension
  `trip length` without a mapped second dimension.
- `Submodel_EnergySupply_v4.mdl` and `Submodel_MicroClimate_v4.mdl` translate but fail at initialisation: their
  data variables (8 and 4) come from Vensim data sets (`es4.vdfx`, `ES_inputs.vdfx`, `mc0.vdfx`, `mc1.vdfx`,
  `mc_cal.vdfx`) that are not in the repository and that PySD cannot read.

Needed from Martin: the input data sets as CSV or tab files, the Vensim run results as CSV (`Reference`, `PI_all`,
the single-measure runs, `es4`, `mc0`, `mc1`) with city, PI and parameter set of each run, and a decision on a
PySD-compatible copy of `TR ShorterTrips`. Until then the port is checked only against the Granollers v8
checkpoints (June 2026) and an earlier Vensim Tallinn car share.

## 5. Levers

`tests/test_levers.py`, `docs/levers.md`: 10 mobility, 5 energy-demand and 6 supply levers in 4 cities.

- At PI = 0 removing any lever changes no output (84 cases).
- At PI = 1 removing a lever moves its indicator in the expected direction in every city where the lever is
  active (car-driver pkm share up for the mobility levers, final energy up for distance, emissions up for EV,
  demand and supply groups, emissions down for electrolysis; the supply group `other`, which mixes fossil and
  renewable plants, has no fixed direction outside Granollers); 21 city-lever pairs are inactive, each with its
  reason (for instance no area toll in Granollers and South Westphalia, street greening only in Granollers and
  there with factor 0).
- Granollers: BAU 47.0 kt and PI = 1 33.0 kt in 2050 (14.0 kt; 47.0 and 32.9 kt with `mode_specific`). BAU and
  pathway share the EV curve (80 % in 2050) and, without `bau_growth`, the CETS building and industry pathway
  (building and industry fuels identical). The gap is local gas CHP power (-11.7 kt; the supply group `other`) and
  mode shift (transport -1.8 kt, car-driver share 59.1 % to 50.1 %), plus -0.49 kt grid import. In Tallinn the
  EV lever alone adds 100 kt in 2050 when removed.

## 6. Results table and golden files

Results (`README.md`, `scripts/make_results_table.py`, pkm method `centroid`):

| City | Scenario | Emissions 2019 (kt CO2) | 2030 | 2050 | Change 2019-2050 | Cumulative 2019-2050 (Mt CO2) | Final energy 2050 (GWh) |
|---|---|---:|---:|---:|---:|---:|---:|
| Tallinn | BAU (PI = 0) | 2607.9 | 1415.9 | 1017.6 | -61 % | 47.82 | 9,438 |
| Tallinn | PI = 1 | 2607.9 | 1165.2 | 144.1 | -94 % | 34.88 | 6,891 |
| Granollers | BAU (PI = 0) | 311.9 | 197.9 | 47.0 | -85 % | 5.52 | 1,362 |
| Granollers | PI = 1 | 311.9 | 189.9 | 33.0 | -89 % | 5.21 | 1,349 |
| Naples | BAU (PI = 0) | 2432.5 | 2483.2 | 2349.9 | -3 % | 78.08 | 8,783 |
| Naples | PI = 1 | 2432.5 | 1830.0 | 198.1 | -92 % | 46.02 | 5,970 |
| South Westphalia | BAU (PI = 0) | 10528.6 | 9600.4 | 8498.8 | -19 % | 303.82 | 49,876 |
| South Westphalia | PI = 1 | 10528.6 | 6223.2 | 211.4 | -98 % | 152.95 | 30,354 |

Golden-file change (`CHANGELOG.md`): one, the switch of the baseline from `mode_specific` to `centroid` (decision
of Martin Zach), which changes `energy_demand.csv` and `energy_supply.csv` of all cities; mobility and
microclimate unchanged; the model code is unchanged. The handover's numbers (`mode_specific`) are reproduced
exactly by `scripts/run_model.py --pkm-method mode_specific`.

## 7. Open items and TODOs for Martin

1. **Vensim exports and `TR ShorterTrips`** for the port verification (section 4).
2. **Fig. 8b.** `paper/fig8b_granollers_car_share.csv` holds two transferred variants (similarity-weighted D56,
   and Tallinn's parameters). A recalibrated Granollers variant does not exist in the current code: either fit
   the logit to the v8 checkpoints, or use the class-R state of commit `4bc35fc` (`mode_specific`), which met
   them (car and active within about 0-9 %, PT +22 % in 2030). Decide which.
3. **Granollers calibration.** The transfer misses the v8 trajectories after 2019 (section 3); README and
   `docs/calibration.md` state it as open.
4. **Review record.** `docs/development.md`, table "AI assistance": state which parts were reviewed and how.
5. **Licence checks.** Confirm with the data owners that "no approval needed" covers CC BY 4.0; check the KNOWING
   Consortium Agreement and Data Management Plan (not available here).
6. **Zenodo DOIs** of the published Vensim models (D2.4 Table 21) for the README; enable the Zenodo-GitHub
   integration and tag `v1.0.0` when the numbers are final, then re-run `scripts/make_paper_results.py` from the
   tag.
7. **Provenance gaps.** `docs/data_provenance.csv`: sources marked TODO (Tallinn 5, Naples 3, South Westphalia 4)
   and the Granollers primary sources; the decision log D32-D60 (regsim) is not in the repository: publish it or
   summarise the decisions the paper cites.
8. **Fit bounds.** Lever factors of 0.01 (South Westphalia road pricing, cycling, car passenger) lie on the lower
   bound of the fit; confirm from the regsim log whether 100 (Naples cycling, South Westphalia parking) is an
   upper bound.
9. **Input data.** The Tallinn CETS row `EN_freight Tr_other` is negative (-38.9 GWh in 2019, +8.7 GWh in 2050);
   in Tallinn and Granollers the industry carrier rows sum to less than the industry total
   (`paper/fig6_tallinn_energy_demand.csv`, carrier "not specified"). Check with MAED-City.
10. **Parameters without effect** under the logit mode choice and fields never read (`docs/development.md`):
    remove or document in the paper.
11. **Open model items** (README): Python ports of Naples flooding and South Westphalia land use; heat-health
    calibration (candidate Naples). The handover also mentions an issue list: GitHub issues were not created;
    say if they should be.
