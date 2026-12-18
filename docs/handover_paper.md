# Handover to the paper (state of 15 December 2026)

Model state: `main` at `a45ea4a` (pull request #30 merged with a merge commit; model changes `1ebf5aa` and the
district-heat switch of item 3). The tag `v1.0.0-rc1` is not set yet. Regenerate the quoted numbers from the merged
commit before submission (`scripts/make_paper_facts_v5.py`, `scripts/software_facts.py --tests`).

All numbers below are taken from files written by script runs; the file is named with each item.

## Model changes since the release candidate

1. **Trips of the population change** (Vensim `TR DemandIncreasePop`; `CHANGELOG.md`, Unreleased). New residents
   make the base-year trips per person, split as the base-year trips. Before, the number of trips stayed constant and
   the distance per inhabitant fell with a growing population.
   - The factor 12 of the Vensim equation is no deviation: the Vensim population data `HB PopNetIncrease` are per
     month (a remainder of the monthly model before v10), and the factor 12 converts them to the annual time step.
     The port uses the annual change of ABM light without the factor and adds the same trips. The published Vensim
     model integrates its population from the monthly data without the factor, so its population grows twelve times
     too slowly (Tallinn 2019-2050 +1.6 % instead of +19.3 %) and its distance per person is 17.4 % too high in
     2050; `TR EVChangeRate` keeps a monthly rate and the switch `Time > 120` (`docs/port_verification.md`, section
     "Time unit of the published mobility model"; `scripts/vensim_time_unit_check.py`). The port is not affected;
     the paper may mention it where it describes the port, and the authors of the Vensim model should be told.
   - Effect (`CHANGELOG.md`): population 2019-2050 Tallinn +19.5 %, Naples -6.2 %, South Westphalia -8.3 %;
     transport final energy 2050 at PI = 0 Tallinn +9.7 %, Naples -6.2 %, South Westphalia -2.7 %; Granollers has no
     population change. Tallinn pathway fit RMSE 1.02 -> 0.79 pp; no parameter was refitted.
2. **Gradual phase-out of the demand-filling fossil power** (Vensim `ES phase out fosssile`): a tenth of the
   capacity per year instead of zero after ten years. South Westphalia at PI = 0: 464 (2020), 180 (2029), 162 (2030),
   20 GWh (2050); the step of -283 kt in 2030 of its reference is gone. Port verification `power_fossil` max
   difference to Vensim 9.92 -> 1.15 GWh.
3. **District heat of fossil CHP plants** (`EnergySupplyConfig.dh_chp_boiler_import_heat`; `CHANGELOG.md`,
   Unreleased). Vensim does not read the heat of the fossil CHP rows of the supply table and assigns it to the
   electric boilers. The port now fills the district-heat gap with this heat first in Tallinn (Peat CHP, 25.95 GWh in
   2019) and South Westphalia (Natural Gas CHP 18 and Peat CHP 64 GWh in 2019); both fall to 0 by 2050. This is a
   deliberate deviation from Vensim (`docs/port_verification.md`, section "Energy supply"). Total emissions
   2019: Tallinn 2,607.9 -> 2,587.5 kt, South Westphalia 10,938.8 -> 10,906.4 kt; 2050 at PI = 1 unchanged (148.7 and
   196.5 kt); results table in `README.md`.
4. **Adjustment rate** (no model change): literature basis of the bound 0.5 in `docs/calibration.md`, section
   "Adjustment rate"; new provenance type `literature`; new `docs/limitations.md`.

## Numbers of the draft that change

`docs/paper_facts_v5.md`, section "Numbers quoted in draft v5": the table gives draft v5, the current value and the
cause of each change. Eleven items change with items 1 and 2 (cause column names them); "Remaining transport
share of 2050 PI = 1 emissions" changes with these fixes only, "Tallinn 2019 grid import share" with item 3 only
(65 %, 1,686.4 of 2,587.5 kt). Tests: 331 passed, 16 xfailed (`docs/software_facts.md`).
Figure data `paper/*.csv` and `paper/figures/` are regenerated (`paper/README.md`).

## Reading of the time series

- Tallinn emissions 2023 -> 2024: a kink, not a step. The grid emission factor of imported electricity has anchors
  in 2019, 2024, 2030 and 2050 and is linear between them; 2023 -> 2024 is the last year of the steepest segment.
- South Westphalia 2029 -> 2030: the former step of the reference is gone (item 2 above).

## Points for the text (limitations or decisions)

- One adjustment rate for all measures (`docs/limitations.md`).
- Granollers is a transfer case: it meets the v8 checkpoints only in 2019 (car-driver share 2050 about 51 % against
  16 %; strict `xfail` tests, `docs/calibration.md`).
- Identifiability of lever factors (`docs/paper_facts_v5.md`, section "Identifiability"): South Westphalia parking
  at the bound 100 (objective -1.5 % at 110); South Westphalia car passenger and cycling not identifiable below 3.16
  and 0.316.
- South Westphalia pathway fit RMSE 1.58 -> 1.69 pp after the cycling decision of 11 December 2026.
- Parameter sources (issue #7): no parameter of `docs/data_provenance.csv` names a TODO any more (15 December 2026).
  The ABM light time bonuses come from D3.3 Table 1, D3.4a Table A-27 and D3.5 Table 23; the remaining assumptions
  (Granollers v8 values, energy cost per km of electric cars in Naples and South Westphalia, the South Westphalia
  public-transport placeholder, the Tallinn city area) are listed in `docs/limitations.md`, section "Parameter
  sources". The regsim decision log is public (`docs/development.md`).
- Vensim transport sub-model: version 1.2 on Zenodo (10.5281/zenodo.25230023, published 15 December 2026; concept
  DOI 10.5281/zenodo.18420489) multiplies `HB PopNetIncrease` by 12 in `HB Population`, as described
  in `docs/port_verification.md`, section "Time unit of the published mobility model"; the other two monthly
  elements are documented, not changed. Cite version 1.2.
- Open items of the README: Naples flooding scaling to SFINCS, South Westphalia forest calamity not ported (issue
  #3), South Westphalia heat-health curve digitised from the published figure.
- Citations still open: D1.3 and D2.1.
- South Westphalia electricity 2050: IESopt exports on balance in the Normal Year 2050 (imports 4,202 GWh, exports
  4,423 GWh, net export 221 GWh; self-sufficiency 101 %, D3.5 sections 5.4.8.1 and 5.4.9) and imports on balance in
  the Heatwave Year (1,883 GWh). The model, an annual balance, imports 515.7 GWh net in 2050 at PI = 1, mainly
  because its MAED-City core electricity demand is higher (17,482 against 16,888 GWh in IESopt;
  `docs/port_verification.md`, section on the IESopt balance; this section, `outputs/iesopt_model_2050.csv` and
  `docs/handover_dashboard_iesopt.md` still gave 619.9 GWh from before item 1 and are regenerated).
- South Westphalia electricity 2019: the supply table takes D3.5 Table 20 (local generation 4,747 GWh, import
  3,560 GWh, export 0, core demand 8,306 GWh, self-sufficiency 57 %, as section 5.4.9 states). The model's net
  import of 3,297.9 GWh is its MAED-City demand (8,044.9 GWh) minus the same generation; the difference to
  3,560 GWh is the demand. The text of D3.5 section 5.4.4 (about 67 % and imports of about 2,621 GWh) follows
  Table 15, whose gas CHP (375 GWh) and biomethane CHP (333 GWh) are about ten times the values of Table 20 (38 and
  33 GWh; `data/Supply_Data_SouthWestphalia.xlsx`, sheet provenance, already notes them as inconsistent with the
  capacities). 2,621 GWh is also the electrolyser electricity of 2050 in Table 20. Quote the base-year import of
  Table 20 or the model, not the 2,621 GWh of the text.
- South Westphalia land sink: afforestation lies below the CLUMondo baseline while cropland and pasture are
  converted (gradual run: mostly until 2047; -243.7 kt in 2030, +452.7 kt in 2050 at PI = 1). D3.5 gives the
  causes in its method sections: a carbon loss on conversion in all four carbon pools, the soil included (section
  5.2.3, conversion penalty from Schulp et al. 2008), and the slow build-up of young stands (section 5.2.4); no
  existing forest is converted in the afforestation runs.
- D3.5 p. 21 gives the no-change baseline as 1.89 "t C ha-1 yr-1"; with p. 17 (2.15 Mt C per year = +13.8 %) it is
  1.89 Mt C per year, so the unit on p. 21 is probably a typing error.

## Task D: transfer band of Granollers (Figure 5b)

Re-analysis of the band after author comment [29] on draft v6.3: `docs/transfer_band.md`, written by
`scripts/transfer_band_analysis.py` (regsim `8915d0d`, seed 20261216, 1,000 draws per variant); data in
`data/transfer_band_granollers/`. Numbers below are those of the configuration with street greening (G2 decision of
18 December 2026); street greening is not transferred and stays at its value in every draw. No change to `city_config.GRANOLLERS`, to the other cities or to regsim. The
transferred effects are % changes of car trips in 2040 (the ABM light unit), not pp of the pkm share.

- **Origin of the band.** The pooled band 0.27-3.47 (median 0.61) of D56 is the spread of the 23 cross-test ratios of
  the similarity-weighted leave-one-out rule, the Granollers rule (reproduced: 0.27 / 0.61 / 3.49 as 10/50/90 %
  quantiles); the 44 single-donor ratios spread wider (0.22 / 1.00 / 4.50). `cross_test_ratios.csv` lists all of them.
- **Recommendation.** Draw the band of Figure 5 as the 10-90 % range of variant (a), one ratio per measure drawn
  independently from the 23 ratios (`paper/figures/fig5_granollers_transfer_alt_a.png`), and name the D69 ends in the
  caption only (authors' decision of 17 December 2026). The cross test supports independence: only 11 % of the variance of the log
  ratios lies between the target cities, so a city's measures do not err together, and setting all five measures
  to the same end at once (D69 ends) is the extreme case. The band stays wide: the ratios span an order of
  magnitude, and public transport optimisation and road pricing carry most of it (one measure at its D69 end moves
  the 2050 car-driver share by 10.9 and 10.3 pp, parking management by 0.5 pp). A narrower band needs ABM light runs
  for Granollers or more donor cities, not another statistic; the common factor (b) and the Tallinn-Naples pairs (c)
  are not narrower.
- **Numbers for Section 6.3 and the caption** (variant (a), PI = 1, 10-90 %; current configuration in brackets):
  car-driver pkm share 2030 48.5-53.8 % (52.6 %), 2040 28.2-48.9 % (44.1 %), 2050 22.3-46.2 % (40.3 %), median of the
  draws 38.0 % in 2050; BAU 58.1 % in 2050. Total emissions 2050 26.5-31.9 kt (30.6 kt), transport emissions
  11.1-16.4 kt (15.1 kt); BAU 249.1 kt. D69 ends for comparison: 20.0-48.4 % and 25.9-32.4 kt. Caption proposal:
  "Shaded: 10-90 % range of 1,000 draws of the cross-test ratios, one per measure; dashed: median of the draws. With
  all five measures at the weak or strong end of their transfer band at once, the 2050 car-driver share would be
  48.4 % or 20.0 % and the emissions 32.4 or 25.9 kt."
- **"Large for the modal split but small for the emission pathway"** still holds: the 10-90 % range is 23.9 pp of
  car-driver share but 5.4 kt of emissions in 2050, 2.2 % of the BAU emissions; the pathway cuts the 2050 emissions
  by 87-89 % of BAU across the range. Only transport emissions depend on the band, and they are small in 2050.
- Centring the band at the median ratio (d) would raise the 2050 car-driver share to 44.7 % (31.6 kt); reported in
  `docs/transfer_band.md` only. In 8 % of the draws of (a) the cycling effect lies beyond what the lever reaches
  (the single-measure effect of cycling saturates at -6.5 %) and takes the bound.

## Task E: additional checks for draft v6

Scripts on SD model commit `d609514` (model files identical to the paper-results commit `a3b5a24` and to the
dashboard pin `ec5cad6`; the diffs touch comments and paper scripts only); regsim `8915d0d`, dashboards `fe1a278`.
Model and calibration unchanged except the Tallinn `output_scale` (E1.1, applied on 17 December 2026).

### E1 Tallinn microclimate

`scripts/microclimate_checks_tallinn.py --rasters <folder of the PALM-4U GeoTIFFs of Zenodo 10.5281/zenodo.25017130>
--boundary <GISCO LAU_RG_01M_2021_4326.parquet>`;
data in `data/microclimate_checks_tallinn/`.

- **Source of the gap (E1.1).** The two sources are different PALM-4U evaluations, not one table aggregated in two
  ways. Change of the full pathway against 2019 in 2030 / 2040 / 2050:

  | Source | Tmax (K) | Tmin (K) | 2019 level |
  |---|---|---|---|
  | class table `mc4_cal_tallinn.csv`, area-weighted | -0.095 / -0.136 / -0.228 | -0.065 / -0.137 / -0.207 | Tmax 29.66, Tmin 21.14 °C |
  | rasters, whole domain | -0.072 / -0.044 / -0.066 | -0.087 / -0.114 / -0.147 | Tmax 29.93, Tmin 21.03 °C |
  | rasters, land cells | -0.082 / -0.049 / -0.084 | -0.093 / -0.128 / -0.168 | Tmax 31.25, Tmin 20.92 °C |
  | rasters, water cells (18-23 % of the domain) | -0.039 / -0.024 / -0.006 | -0.067 / -0.066 / -0.074 | - |
  | rasters, within the city boundary (GISCO LAU 2021) | -0.087 / -0.097 / -0.176 | -0.057 / -0.114 / -0.177 | Tmax 29.65, Tmin 21.18 °C |
  | rasters, land cells within the city boundary | -0.089 / -0.102 / -0.185 | -0.061 / -0.122 / -0.187 | Tmax 30.33, Tmin 21.17 °C |

  The domain means reproduce `PALM_DT` of `calibration_targets.py` exactly. The domain (about 481 km²) is three
  times the city (159 km², of which the city mask covers 1.42 million 10 m cells) and includes sea and surroundings.
  Within the city boundary the raster levels match the class table (Tmax 29.65 against 29.66 °C, Tmin 21.18 against
  21.14 °C): the class table is an evaluation of the city area, and the city means of the rasters are the consistent
  reference for its city average, not the domain means. The changes still differ (class table 2040 Tmax -0.136
  against -0.097 K, 2050 Tmax -0.228 against -0.176 K), from the class weighting or an earlier record; class means
  cannot be recomputed from the rasters without the class mask.

  Consequence for `output_scale`: least squares of the unscaled model cooling (Tmax -0.039 / -0.100 / -0.158 K, Tmin
  -0.034 / -0.086 / -0.137 K) on the city means gives {tmax: 1.12, tmin: 1.316} (residual up to 0.044 K Tmax, 0.012 K
  Tmin) instead of {tmax: 0.481, tmin: 1.203} on the domain means (up to 0.053 / 0.046 K); on city land cells
  {1.176, 1.395}. Applied on 17 December 2026 (authors' decision; CHANGELOG): `output_scale = {tmax: 1.12, tmin: 1.316}`,
  `PALM_DT` set to the city means. Effects:

  | | domain scale (before) | city scale (now) |
  |---|---|---|
  | feature cooling PI = 1, Tmax 2030 / 2040 / 2050 (K) | -0.019 / -0.048 / -0.076 | -0.043 / -0.112 / -0.177 |
  | feature cooling PI = 1, Tmin (K) | -0.041 / -0.104 / -0.165 | -0.044 / -0.113 / -0.180 |
  | feature cooling BAU (development in reference), Tmax / Tmin 2050 (K) | -0.035 / -0.069 | -0.082 / -0.076 |
  | β (cross-calibrated) | 0.116 per K | 0.078 per K |
  | CDD 2050, BAU / PI = 1 | 15.120 / 15.000 | 15.118 / 15.000 |
  | car pkm share, emissions, final energy | - | unchanged (to four decimals) |

  Figure 2 changes (Tmax cooling of the pathway 2.3 times larger, Tmin 9 % larger; `paper/figures/fig2_*`
  redrawn); CDD, transport and energy do not, because β is cross-calibrated to the D3.3 CDD reductions after the
  scaling. Calibration check against the city means: largest error 0.047 K (Tmax 2030), all others up to 0.016 K.
- **Common cooling (E1.2).** 96-99 % of all cells cool or warm by more than 0.01 K in 2030, including the open sea, and
  almost the whole domain-mean change lies in the large-scale part (Gaussian filter, 1 km): local residual
  0.000-0.008 K (domain and land). The maps show ±0.4 K bands along the coast (a shifted sea-breeze front) and smooth broad cooling far
  from any measure. One 30-hour run per scenario with the same WRF forcing gives this pattern when the runs diverge
  chaotically on the meso scale. It is a set-up artefact (run-to-run variability), not advection of the cooling of
  the measures; the 2030 Tmax change of the domain (-0.07 K) is of the same size as this noise.
- **Building coefficient (E1.3)** (K per unit of `Buildings height` = built area % x height / 10 m):

  | Fit | Tmax | Tmin |
  |---|---|---|
  | within classes, area weights (model) | -0.065 | -0.051 |
  | within classes + year terms | -0.060 | -0.043 |
  | leave one class out (range over the 19 classes) | -0.123 to -0.056 | -0.119 to -0.046 |
  | pooled, Vensim structure (one shift per output, no class effects) | +0.009 | +0.016 |

  The negative sign holds in every within-class variant, for Tmax and Tmin, and the year terms (-0.09 / -0.08 /
  -0.12 K Tmax) take up the common cooling without changing it much. It turns positive in the pooled fit, where
  the coefficient compares classes with each other rather than changes within a class. The
  within coefficient rests on a weak co-movement of three scenario runs: across the 19 classes the 2019-2050 change
  of building volume correlates with the PALM-4U class change at -0.35 (Tmax) and -0.10 (Tmin); the largest increases
  are on construction sites, unused land and open land, which change sealing and greenery at the same time. It is a
  statistical association, not a physical night-time effect of buildings. With year terms the mature-tree coefficient changes
  sign (-0.005 to +0.040 K), so the tree coefficients are not identified separately from the common cooling either.
  D3.3 (section 5.5.7.3) states the opposite sign for the night: city growth and new buildings raise the minimum
  temperature, because better insulated buildings keep more heat in the urban fabric; by day the new buildings come
  with tree planting, so their cooling in the class table is that of the trees (section 5.5.7.2). D2.4 (Figure 28)
  shows a positive building term (about +0.7 K, read from the figure) for the industrial class. The negative
  within coefficient therefore contradicts both deliverables, while the pooled fit agrees with them in sign.
- **Industrial class (E1.4).** `paper/fig2_tallinn_class_industrial.csv`: λ x Δfeature with and without the output
  scale, and the PALM-4U class change. 2050: Tmax sealed -0.361 K, buildings -0.183 K, young trees -0.029 K, mature
  trees -0.013 K, sum -0.585 K (scaled -0.655 K) against PALM-4U -0.579 K; Tmin sum -0.504 K (scaled -0.663 K) against
  -0.477 K. In 2030 the buildings term carries the class change (-0.095 of -0.105 K Tmax; PALM-4U -0.089 K).
- **D3.3 and D2.4 (E1.5).** Final public versions of both deliverables (provided by Martin on 17 December 2026);
  Vensim values from `Submodel_MicroClimate_v4.mdl`. City boundary: GISCO LAU 2021 (`--boundary`). Values read from figures are marked "fig.".

  | Quantity | D3.3 | D2.4 / Vensim | Python | Explanation |
  |---|---|---|---|---|
  | model structure | - | O_j = f(I_met) + Σ_i g_ij(I_ij), linear (section 4.2.4); mdl: PeakSummerTemp + TempShift[o] + Σ λ·UF, pooled, weights = class area share | within-class fit with class fixed effects, area weights, output scale on λ | the pooled fit reproduces the D2.4 signs, the within fit does not (E1.3) |
  | classes | - | Corine Land Cover classes (section 4.2.4, Figure 9) | 19 classes of `mc4_cal_tallinn.csv` (names include Urban Atlas classes such as "land without current use") | the class table is the D2.4 calibration table |
  | PALM-4U set-up | four 30-h runs, same WRF day (28 July 2014) in every scenario, 10 m grid (sections 5.5.1-5.5.3) | - | - | identical forcing: the common cooling of E1.2 is run-to-run variability, not climate |
  | industrial class, Tmax terms (level) | - | sealed ≈ +1.0 -> +0.85 K, buildings ≈ +0.7 K, young trees 0 -> ≈ -0.1 K, mature trees ≈ -1.3 -> -1.4 K (Figure 28, fig.) | pooled fit: +1.18 -> +1.04, +0.31 -> +0.33, 0 -> -0.69, -1.49 -> -1.60 K; within fit (changes 2019-2050): -0.361, -0.183, -0.029, -0.013 K | Vensim levels close to the pooled fit except young trees; the within fit gives changes only |
  | industrial class, Tmax 2050, pathway against BAU | - | ≈ 31.9 against ≈ 32.2 °C (Figure 28, fig.), about -0.3 K | PALM-4U class table -0.579 K against 2019; model -0.585 K unscaled, -0.655 K scaled (-0.281 K with the former domain scale) | D2.4 compares with BAU, the model with 2019; D2.4 smaller |
  | new buildings, night | warmer (insulation; section 5.5.7.3) | - (Figure 28 shows Tmax only) | negative coefficient (within fit) | Python contradicts D3.3 |
  | local effect of the measures | up to 3 K on Tmax (section 5.5.7.2) | - | class means, ≤ 0.6 K | averaging over classes |
  | meteorological trend | - | PeakSummerTemp + 1.6 K over 2009-2050 | + 1.6 K x (year - 2019) / 41 | same |
  | CDD | 8.6 (2019), 15 (CETS 2050), 38 (heatwave year; Table 7) | - | 8.6 -> 15.12 (BAU), 15.00 (pathway) | CETS trajectory taken over |
  | CDD reduction of the full pathway 2030 / 2040 / 2050 | -0.8 / -1.0 / -1.2 % (section 5.5.7.6) | - | -0.34 / -0.87 / -1.39 % (β cross-calibrated, 0.078 per K since the city scale) | β fitted to D3.3; the model cooling grows with the trees, D3.3 rises less |
  | city-average cooling | not given as a number | - | class table x output scale | scale fitted to the raster means within the city boundary (E1.1) |

  The docstring of `microclimate.py` now gives β = 0.078 (it gave 0.09 from an earlier fit).
  Pathway minus BAU at PI = 1 against PI = 0 (the dashboard comparison) is smaller, CDD -0.00 / -0.27 / -0.79 %,
  because the new buildings of the scenarios belong to the reference (`development_in_reference`).
- **Recommendation (E1.6).** Show the city average only, as the change of the full pathway against 2019 with the
  PALM-4U raster means within the city boundary as reference points, and state that changes below about 0.1 K lie within the run-to-run
  variability of single PALM-4U runs. A class panel would display coefficients that are not identified (the tree
  terms change sign with year terms, the building term with the fit structure). Describe the building contribution
  as a statistical association within the scenario runs ("in the PALM-4U runs, classes with new building volume
  cool more"), not as a cooling effect of buildings at night, and cite D3.3 for the physical
  effect (new, better insulated buildings warm the night). If Figure 2 keeps the industrial class, label the terms
  as a decomposition of the fit and note that D2.4 Figure 28 shows the building term with the opposite sign.
- Open: the class mask of the PALM grid (class means from the rasters).

### E2 Tallinn BAU car share against ABM light

`scripts/bau_decomposition_tallinn.py`; data in `data/bau_decomposition_tallinn/`. Car (driver + passenger) pkm share,
PI = 0, centroid:

| | 2019 | 2030 | 2040 | 2050 | change |
|---|---|---|---|---|---|
| model | 53.11 % | 52.02 % | 51.11 % | 50.68 % | -2.43 pp |
| ABM light reference | 53.11 % | 52.67 % | 52.19 % | 51.76 % | -1.35 pp |

Effect of each driver in 2050 (full run minus run without the driver): car cost per km -2.68 pp (without it the share
rises by +0.25 pp), population +0.34 pp (more internal pkm, which have the higher car share: internal pkm share
0.370 -> 0.411), CDD +0.004 pp, EV fleet share +0.025 pp, partial adjustment (`logit_adjustment`) +0.05 pp; with all
drivers off the share does not move. ABM light declines within the segments (internal 56.9 -> 55.6 %, OD 50.9 ->
49.5 %) because its 2050 demand places the new residents differently, and its OD trips grow by 15 % (420,511 ->
482,713), whereas the model holds the OD population constant (110,281).

**Recommendation.** The model's stronger BAU decline comes from the car cost per km path (fuel 0.17 -> 0.20, electric
0.20 -> 0.12 EUR/km), which the ABM light reference runs do not contain; a BAU correction is not justified because the
cost path is a scenario assumption of the BAU, and it should be named in the text. Calibration unchanged.

### E3 data for Table 4 and the backcast figure

`scripts/paper_per_capita.py --dashboards <path of knowing-city-dashboards>`:

- `paper/population_by_region.csv`: population of the energy balance (MAED-City CETS) and of the mobility zones
  (internal, OD), 2019-2050, BAU and pathway (identical; population is exogenous). The bases differ: Tallinn 436,772
  against 427,216 in 2019; Naples 954,300 against 1,065,939 (municipality against the internal zone of the ABM);
  Granollers 60,108 -> 76,500 in the energy balance, constant 60,108 in mobility.
- `paper/table4_per_capita.csv` on the energy-balance population, the basis of the D3.3 indicator (Tallinn 2019:
  901 kt / 436,772 = 2.06 t). Within the city (without imported electricity), t per inhabitant 2019 / 2030 / 2050,
  pathway: Tallinn 2.06 / 1.25 / 0.12, Naples 2.75 / 1.92 / 0.20, South Westphalia 6.94 / 4.62 / 0.15, Granollers
  3.25 / 2.18 / 0.38; the file adds BAU, the totals with imported electricity, the change, the cumulative sum
  2019-2050 and final energy per inhabitant 2050.
  Check against D3.3 (sections 5.3.3.3-5.3.3.5): population 436,772 -> 521,127 (same); CO2 per inhabitant
  without electricity supply 2.06 -> 0.09 t (CETS) and 2.06 -> 2.03 t (BAU, 994 kt) against the model 2.06 -> 0.12 t
  and 2.06 -> 1.89 t (984 kt); final energy per inhabitant 2050 13.5 (CETS) and 18.7 MWh (BAU, from 18.2) against
  13.3 and 18.4 MWh.
- `paper/backcast_tallinn_series.csv`: change of CO2 per inhabitant within the city against 2019 for the dashboard
  pathway and the backcast solution closest to it (`cities/tallinn/results/backcast_deviation.json` of the
  dashboards; the handover's `backcast_deviation_check.json` does not exist), with the four D3.3 targets. The backcast
  was solved on the mobility population; t per inhabitant on both bases are given. Pathway -39.4 / -57.4 / -74.0 /
  -94.4 %, backcast -44.7 / -64.8 / -76.2 / -97.0 % against the targets -44.7 / -61.2 / -76.2 / -95.6 % (2030 / 2035 /
  2040 / 2050).
- `paper/backcast_tallinn_multiples.csv`: lever, multiple, natural-unit level and whether it shifts timing (tempo).
  Largest moves: district heating tempo x1.31 (power-to-heat target year 2035), EV x1.195 (zero-emission car share
  96 % by 2050), area toll x1.10; the other levers stay within 0.99-1.04.

## Task F: Tallinn microclimate fit in the Vensim structure

Branch `claude/kind-cerf-g4pz6m` from `main` at `1fb1b1a`. Configured: the Vensim values of `mc1.cin` (decision
of 17 December 2026, F6).
`scripts/microclimate_fit_tallinn.py` writes `data/microclimate_fit_tallinn/`.

Code: `microclimate.calibrate(data, method, change_weight)` with the methods `within` (the default, unchanged; Naples
and Granollers keep it), `pooled` (the structure of `Submodel_MicroClimate_v4.mdl`: one shift per output, no class
effects, weights = class share of the city area) and `joint` (the pooled equations and the within-class changes
together). `MicroclimateConfig.fit_method`, `change_weight` and `lam` select the method or give λ directly. In
every method the class shifts reproduce the 2019 class levels exactly, so only λ differs. A fourth variant,
`vensim`, uses λ of the published Vensim calibration (`mc1.cin` of the microclimate sub-model version 1, Zenodo
10.5281/zenodo.18420255) without refitting.

The pooled fit leaves out the 1.6 K trend of `CL PeakSummerTemp`. All PALM-4U runs share one forcing (D3.3
5.5.1.2), so the trend is not in the data. The E1 pooled fit had taken it out of the PALM-4U temperatures, as a
literal Vensim calibration would; this is the cause of its large young-tree term (F2).

### F1 Coefficients and fit

λ in K per feature unit (sealed area in %, buildings = built area % x height / 10 m, young trees per % of city
area, mature trees per % of city area / 100):

| method | output | sealed | buildings | young trees | mature trees | scale | 2019 levels RMSE / R2 | class changes RMSE 2030 / 2040 / 2050 |
|---|---|---|---|---|---|---|---|---|
| within (before) | Tmax | 0.0446 | -0.0650 | -0.0002 | -0.0054 | 1.120 | 1.130 K / -0.05 | 0.078 / 0.067 / 0.090 K |
| within (before) | Tmin | 0.0361 | -0.0515 | -0.0003 | -0.0137 | 1.316 | 0.877 K / -0.56 | 0.056 / 0.074 / 0.095 K |
| pooled | Tmax | 0.0118 | 0.0063 | -0.0001 | -0.0449 | 3.720 | 0.571 K / 0.73 | 0.100 / 0.134 / 0.206 K |
| pooled | Tmin | 0.0206 | 0.0134 | -0.0021 | -0.0031 | 1.507 | 0.204 K / 0.92 | 0.095 / 0.095 / 0.119 K |
| joint (change weight 1) | Tmax | 0.0131 | 0.0069 | -0.0014 | -0.0460 | 1.675 | 0.571 K / 0.73 | 0.085 / 0.081 / 0.137 K |
| joint (change weight 1) | Tmin | 0.0207 | 0.0129 | -0.0020 | -0.0029 | 1.589 | 0.204 K / 0.92 | 0.089 / 0.094 / 0.121 K |
| Vensim `mc1.cin` | Tmax | 0.0138 | 0.0185 | -0.0014 | -0.0449 | 1.982 | 0.609 K / 0.69 | 0.084 / 0.095 / 0.153 K |
| Vensim `mc1.cin` | Tmin | 0.0203 | 0.0180 | -0.0037 | -0.0045 | 0.882 | 0.216 K / 0.91 | 0.178 / 0.134 / 0.119 K |

Level RMSE and R2 refer to the Vensim structure: one shift per output, λ unscaled. The within fit cannot explain
the class levels (negative R2); the pooled fits explain 73 % (Tmax) and 92 % (Tmin) of their variance.

### F2 Signs

Sealed area warms, buildings warm and trees cool in the pooled, joint and Vensim variants, for Tmax and Tmin. This
agrees with D2.4 (Figure 28; section 4.2.4) and D3.3 (5.5.7.2-5.5.7.3: unsealing cools mostly at night, trees
mostly by day, new insulated buildings warm the night). No coefficient keeps an implausible sign, and none is
constrained.

**Young trees.** The Vensim λ reproduce D2.4 Figure 28 for the industrial class. Unscaled Tmax terms, 2019 -> 2050:
sealed 0.97 -> 0.86 K, buildings 0.62 -> 0.68 K, young trees 0 -> -0.18 K, mature trees -1.35 -> -1.46 K; Figure 28
read: about +1.0 -> +0.85, +0.7, 0 -> -0.1, -1.3 -> -1.4 K. Figure 28 is therefore the `mc1.cin` calibration. The
-0.69 K of E1 came from the pooled fit with the PeakSummerTemp trend taken out of the data. Young trees are zero in
2019 and rise like the trend, so they absorbed it (λ -0.0053). Without the trend the young-tree λ is -0.0001
(pooled) or -0.0014 (joint, the same as Vensim). The unit of the feature (trees per % of city area, as in the mdl)
is the same in all variants and is not the cause.

### F3 City average

Output scales are fitted to the PALM-4U means within the city boundary (E1.1; the unrounded values of `PALM_DT`).
Deviation of the scaled model from the city means, 2030 / 2040 / 2050:

| method | Tmax (K) | Tmin (K) | largest | within 0.06 K |
|---|---|---|---|---|
| within (before) | +0.044 / -0.015 / -0.001 | +0.012 / +0.001 / -0.003 | 0.044 | yes |
| pooled | **+0.102** / +0.032 / -0.003 | -0.045 / +0.012 / +0.022 | 0.102 | **no** |
| joint | +0.008 / -0.012 / +0.004 | -0.044 / +0.012 / +0.020 | 0.044 | yes |
| Vensim `mc1.cin` | +0.010 / -0.005 / -0.001 | -0.054 / +0.009 / +0.036 | 0.054 | yes |

The pooled fit alone does not reproduce the Tmax change in 2030 (model +0.015 K, PALM-4U -0.087 K). The class
levels determine its λ, and the early sealing of the 2030 scenario then outweighs the young trees. Two routes meet
the tolerance with plausible signs:
- the joint fit with change weight 1, where each class-year counts once as a level and once as a change. Weights
  1-10 keep all signs and stay within 0.015 K for Tmax. From a change weight of about 30, the building λ turns
  negative again (Tmax).
- the published Vensim λ. Here the largest deviation is 0.054 K (Tmin 2030), close to the tolerance.

A single scale per output remains necessary in both routes: the unscaled city changes are 0.5-0.6 of the PALM-4U
city means for Tmax and Tmin.

### F4 Consequences (after the output scale; β re-cross-calibrated)

Contributions by feature to the city-average change against 2019, K, 2050 (2030 / 2040 in
`data/microclimate_fit_tallinn/contributions.csv`):

| | within (before) | joint | Vensim `mc1.cin` |
|---|---|---|---|
| PI = 1, Tmax: sealed / buildings / young / mature / total | -0.081 / -0.082 / -0.010 / -0.004 / -0.177 | -0.036 / +0.013 / -0.093 / -0.057 / -0.172 | -0.045 / +0.041 / -0.108 / -0.066 / -0.178 |
| PI = 1, Tmin: sealed / buildings / young / mature / total | -0.078 / -0.076 / -0.014 / -0.013 / -0.180 | -0.054 / +0.023 / -0.123 / -0.003 / -0.157 | -0.029 / +0.018 / -0.127 / -0.003 / -0.141 |
| BAU (development in reference), Tmax / Tmin | -0.082 / -0.076 | +0.013 / +0.023 | +0.041 / +0.018 |
| share of building development in the 2050 change, Tmax / Tmin | 46 % / 42 % (cooling) | -8 % / -15 % (warming) | -23 % / -13 % (warming) |
| β (per K) | 0.078 | 0.081 | 0.082 |
| CDD reduction of the full pathway 2030 / 2040 / 2050 (D3.3: 0.8 / 1.0 / 1.2 %) | 0.34 / 0.87 / 1.39 % | 0.73 / 0.86 / 1.33 % | 0.78 / 0.85 / 1.31 % |
| CDD 2050, BAU / PI = 1 | 15.118 / 15.000 | 15.225 / 15.000 | 15.236 / 15.000 |
| car pkm share 2050, BAU / PI = 1 | 50.68 / 28.54 % | unchanged | unchanged |
| emissions 2050, BAU / PI = 1 (total, kt) | 1,049.917 / 148.657 | 1,049.918 / 148.657 | 1,049.918 / 148.657 |
| final energy 2050, BAU / PI = 1 (GWh) | 9,568.80 / 6,933.72 | 9,568.81 / 6,933.72 | 9,568.81 / 6,933.72 |

- **PI = 1.** The CDD of the full pathway stay at CETS, so mobility and energy do not change.
- **BAU.** It now warms instead of cooling. Its CDD rise by 0.8 % with the Vensim values (15.12 -> 15.24 in 2050;
  joint 0.7 %), which changes BAU cooling electricity by the same share and emissions and car shares by at most
  4e-6 relative.
- **Naples and Granollers.** They have their own class tables and the within method, so they are not affected.

### F5 Paper data (Vensim values, as configured)

Regenerated with the Vensim values: `paper/fig4_tallinn_microclimate.csv`, Figure 2,
`paper/fig2_tallinn_class_industrial.csv`, the other Tallinn exports of `paper/`, `docs/calibration.md` (method text
and PALM-4U table), `docs/data_provenance.csv` (`lam`, `output_scale`) and the golden files of Tallinn.

Numbers for Sections 4.5 and 5.1 (Vensim values [joint fit in brackets]):
- PALM-4U city means 2030 / 2040 / 2050: Tmax -0.087 / -0.097 / -0.176 K, Tmin -0.057 / -0.114 / -0.177 K.
- Model 2030 / 2040 / 2050, PI = 1: Tmax -0.078 / -0.102 / -0.178 K, Tmin -0.111 / -0.105 / -0.141 K
  [2050: -0.172, -0.157 K].
- Largest deviation: 0.054 K, Tmin 2030 [0.044 K, Tmin 2030].
- CDD reduction 2030 / 2040 / 2050: 0.78 / 0.85 / 1.31 % against 0.8 / 1.0 / 1.2 % (D3.3) [0.73 / 0.86 / 1.33 %];
  beta 0.082 per K.
- Building development in the 2050 change: +0.041 K of -0.178 K Tmax and +0.018 K of -0.141 K Tmin, i.e. it
  offsets 23 % and 13 % of the cooling [+0.013 of -0.172 and +0.023 of -0.157 K].

### F6 State

The pooled fit as specified in F1 misses the tolerance (Tmax 2030: 0.102 K). Both routes of F3 meet it with
plausible signs: the joint fit (0.044 K) and the published Vensim values (0.054 K). Martin Zach chose the Vensim
values on 17 December 2026 (`city_config.py`, `MicroclimateConfig.lam`; output scale {tmax: 1.982, tmin: 0.882}):
they are identical to the published sub-model and to D2.4 Figure 28 and match the D3.3 CDD best. The joint fit
stays available (`fit_method="joint"`, without `lam`).

After the merge, the dashboards pin moves. Only the Tallinn hot-day series and the BAU CDD change there.

## Task G: three model checks from the comments on draft v6.11

Branch `claude/kind-cerf-g4pz6m` from `main` at `06e26f2`. No default configuration changed.

### G1 Trips of new residents

New option `MobilityConfig.new_resident_split`: `"base_year"` (default, Vensim `TR DemandIncreasePop`) splits the
trips of new residents as the base-year trips, `"current"` as the trips of the previous year; both keep the base-year
trips per person. `scripts/new_resident_split.py` writes `data/new_resident_split/`.

Car-driver pkm share, change `"current"` minus `"base_year"` (pp), 2030 / 2040 / 2050:

| Region | BAU | PI = 1 |
|---|---|---|
| Tallinn | -0.002 / -0.004 / -0.006 | -0.025 / -0.065 / -0.097 |
| Naples | 0.000 / 0.000 / -0.001 | +0.019 / +0.050 / +0.086 |
| South Westphalia | +0.000 / +0.001 / +0.001 | +0.003 / +0.007 / +0.011 |
| Granollers | 0 / 0 / 0 | 0 / 0 / 0 |

| Region | pathway RMSE (pp) | single-measure RMSE (pp) | emissions 2050 BAU (kt) | emissions 2050 PI = 1 (kt) |
|---|---|---|---|---|
| Tallinn | 0.730 -> 0.762 | 0.978 -> 0.987 | 1,049.92 -> 1,049.85 | 148.66 -> 148.44 |
| Naples | 1.420 -> 1.427 | 0.469 -> 0.474 | 2,323.76 -> 2,323.76 | 194.92 -> 195.02 |
| South Westphalia | 1.567 -> 1.568 | 1.223 -> 1.223 | 8,363.20 -> 8,363.23 | 196.46 -> 196.49 |
| Granollers | no ABM light run | no ABM light run | 249.10 (unchanged) | 33.04 (unchanged) |

Granollers has no population change in the model, so the option has no effect there (G1 ran before the street greening decision of G2; with it the Granollers values are 249.10 and 30.59 kt, still unchanged by the option). The Tallinn BAU offset against
ABM light (car, driver and passenger: -0.66 / -1.08 / -1.09 pp in 2030 / 2040 / 2050) stays: -0.66 / -1.09 /
-1.10 pp with `"current"`. The option does not explain it.

Recommendation: keep `"base_year"`. The difference is at most 0.1 pp, because the population grows by under 1 % a
year and the logit moves every trip, including those of new residents, towards the current shares at 0.5 per year. The
pathway fit gets slightly worse in all three ABM light cities, so no refit of the logit scale or the adjustment rate
is needed.

### G2 Granollers: v8 against the transferred model

`scripts/granollers_v8_comparison.py` writes `data/granollers_v8_comparison/` (`measures.csv`, `steps.csv`).

Measures at PI = 1, 2030 / 2040 / 2050 (v8: `granollers_integrated_model.py`, each series multiplied by its ramp
RP = 0.5 / 0.75 / 1; configuration: `city_config.GRANOLLERS`, values of the KNOWING pathway figure as stated in
its comments [L]):

| Measure | v8 series | v8 effective (x RP) | configured | transferred factor |
|---|---|---|---|---|
| capacity (factor) | 0.95 / 0.85 / 0.85 | 0.975 / 0.8875 / 0.85 | 0.95 / 0.85 / 0.85 | 0.473 |
| parking cost (factor) | 1.1 / 1.2 / 1.2 | 1.05 / 1.15 / 1.2 | 1.1 / 1.2 / 1.2 | 2.208 |
| road pricing (EUR/km) | 0.10 / 0.30 / 0.30 | 0.05 / 0.225 / 0.30 | 0 / 0.30 / 0.30 | 0.827 |
| cycling attractiveness | 0.5 / 1.5 / 1.5 | 0.25 / 1.125 / 1.5 | 1.0 / 1.5 / 1.5 | 1.193 |
| PT travel time (factor) | 0.95 / 0.85 / 0.85 | 0.975 / 0.8875 / 0.85 | 0.95 / 0.85 / 0.85 | 0.669 |
| car-passenger attractiveness | 0.5 / 1.5 / 1.5 | 0.25 / 1.125 / 1.5 | none | 0.758 |
| street greening (utility, +2 active, +1 PT, -2 car) | 1 | 0.5 / 0.75 / 1 | 0.5 / 0.75 / 1 | 1 (0 until 18 December 2026) |
| area toll | none | none | none | - |
| EV share (%) | 20 / 55 / 80 | 20 / 55 / 80 | 20 / 55 / 80 | - |

By 2050 the two models apply the same values for capacity, parking, road pricing, cycling, PT and EVs. They differ in
the timing (v8 ramps every measure with RP; the configuration takes the pathway-figure values of 2030 and 2040) and in
two measures: car occupancy, which the configuration leaves out, and street greening, which the configuration carried
switched off (factor 0, the transfer has no donor effect for it) until Martin's decision of 18 December 2026 to take
over the v8 effect (factor 1, below).

What D3.4b says (in `KNOWING_D3.4_Final_PU.pdf`):
- Section 6 states that no integrated pathway of mitigation and adaptation was developed for Granollers, for lack of
  quantitative data; mitigation is left to the SD model and the transferability approach (section 6.1, T3.5).
- Section 4.2 lists the planned actions qualitatively, without values:
  - remodelling of Avinguda Sant Esteve, 4 to 2 traffic lanes with trees and greening (2023-2025);
  - new cycling lanes (2023-2024);
  - a low emission zone with pedestrian zones and less road traffic (2020-2023);
  - the splitting of the R3 railway (2024-2026);
  - greening of the centre's streets with 2,000 trees (2024-2027);
  - green axes by 2030.
- Neither the 2009 mobility plan (PMUS) nor road pricing, an EV path or car occupancy appear in D3.4b. The behaviour
  model (section 5.3.4) includes urban greening that removes parking spaces.
- Car occupancy ("car occupancy bonus, carpooling incentives") is a measure of the Naples pathway (D3.4a Table A-32),
  not of Granollers.

Pathway figure (`Figure_pathway_Granollers_KNOWING__final.pptx`; source: measures partly taken over from other
demonstrators, aligned with the available city strategy and discussed with stakeholders, Martin Zach, 18 December
2026) against the configuration:

| Figure | 2030 | 2040 | 2050 | Configuration | v8 |
|---|---|---|---|---|---|
| Transport (1) car capacity | -5 % | -15 % (-1 %/a) | no further reduction | 0.95 / 0.85 / 0.85, matches | same values, ramped |
| Transport (2) parking cost | +10 % | +20 % (+1 %/a from 2031) | no further increase | 1.1 / 1.2 / 1.2, matches | same values, ramped |
| Transport (4) road pricing | - | 0.30 EUR/km, gradual | no further increase | 0 / 0.30 / 0.30, matches | 0.10 in 2030 x RP |
| Transport (5) cycling, SUMP and strategy | 66 % | 100 % | awareness | 1.0 / 1.5 / 1.5 (66 % of 1.5), matches | 0.5 in 2030 x RP |
| Transport (6) PT reliability, travel time | -5 % | -15 % | awareness | 0.95 / 0.85 / 0.85, matches | same values, ramped |
| Transport (8) zero-emission cars | 20 % | 55 % | 80 % | 20 / 55 / 80 %, matches | same |
| car occupancy | - | - | - | none | 0.5 / 1.5 / 1.5 |
| Adaptation (1) green areas and corridors: at least 2,000 trees, 7,300 m² shrubs | by 2030 | continued | continued | street greening (mobility utility, v8 +-2) | street greening +-2, ramped |
| Adaptation (4) de-sealing, permeable pavements | 26,880 m² | - | - | microclimate lever (dashboard) | - |

The transport measures of the figure match the configuration value for value; the numbering (1), (2), (4), (5), (6),
(8) follows the Naples measure list, without (3) area toll and (7) 15-minute city. Car occupancy is not on the figure.
Street greening is not a transport measure of the figure: it is adaptation measure (1), green areas and corridors with
at least 2,000 trees by 2030, continued to 2050. Its effect on mode choice (v8: utility +2 for walking and cycling, +1
for PT, -2 for car) is an assumption of v8 without a source.

The values of the "KNOWING pathway figure" in the configuration are thus not from D3.4b. Capacity, parking and PT
equal the v8 series, and cycling and road pricing carry the comment "pathway figure"; the source of the figure is
given above. Street greening has a qualitative basis in D3.4b (lane reduction with trees, street greening), car
occupancy has none.

Decomposition of fossil car km per resident in 2050 (v8 111; transferred model before street greening 745), each step
added to the previous; row C is the configuration since 18 December 2026 (T0 with street greening, factor 1):

| Step | 2030 | 2040 | 2050 | car pkm share 2050 (driver + passenger) | change 2050 |
|---|---|---|---|---|---|
| T0 transferred model before street greening (factor 0) | 3,309 | 1,707 | 745 | 59.3 % | |
| C T0 + street greening (factor 1), the configuration | 3,071 | 1,454 | 589 | 46.8 % | -156 (against T0) |
| T1 + v8 timing (RP ramp) | 3,324 | 1,765 | 751 | 59.9 % | +6 |
| T2 + v8 car occupancy (factor 0.758) | 3,328 | 1,776 | 759 | 60.5 % | +8 |
| T3 + v8 street greening (factor 1) | 3,092 | 1,530 | 605 | 48.1 % | -154 |
| T4 + all lever factors 1 | 3,062 | 1,438 | 542 | 42.8 % | -63 |
| T5 v8 structure (mode-change flows, class-R port of v8) | 2,698 | 968 | 182 | 16.2 % | -360 |
| v8 | 2,587 | 773 | 111 | 16 % (slides) | -71 (rest) |

Sources of the gap of 634 km: measures 140 km (22 %: street greening -154, car occupancy +8, timing +6), calibration
63 km (10 %, the transferred lever factors), model structure 360 km (57 %, the pairwise mode-change flows of v8 with
its hand-tuned attractiveness against the logit with the scale of 0.19 transferred from Tallinn and Naples), and 71 km
(11 %) that the class-R port of v8 does not reproduce. Car occupancy raises the car share, because car passengers count
as car. Fitting the logit to the v8 checkpoints needs a scale at the upper bound of 2.0
(`docs/calibration.md`, "Granollers: fits to the v8 checkpoints").

Decision (Martin Zach, 18 December 2026): street greening, adaptation measure (1) of the pathway figure, enters the
Granollers pathway with the v8 effect, through the existing `street_green` lever (`street_green_by_pi`,
`policy_street_green` 0.5 / 0.75 / 1 in 2030 / 2040 / 2050, factor 1 [A]). Car occupancy stays out: it is not on the
pathway figure and is a Naples measure. At PI = 1 in 2050 the fossil car km fall from 745 to 589 per resident, the car
pkm share (driver and passenger) from 59.3 % to 46.8 %, and the total emissions from 33.04 to 30.59 kt; in 2030 the
emissions are 187.31 kt. BAU is unchanged (249.10 kt in 2050).

Paper sentence (Section 6.3): "D3.4b describes the planned mobility actions of Granollers only qualitatively. Both
models apply the same 2050 values for capacity, parking, road pricing, cycling, public transport and electric cars;
both take over the street greening of the pathway figure with the mode-choice effect assumed in v8. v8 adds a
car-occupancy measure and lets travellers change mode through hand-tuned pairwise flows. Most of the remaining
difference in fossil car kilometres in 2050 (111 against 589 km per resident, 360 of 478 km) comes from that
mode-change structure."

### G3 Flooding: annual coupling

Sources: D2.4 sections 4.2.8 and 6.3; D3.4a (in `KNOWING_D3.4_Final_PU.pdf`) sections 4.3.3, 5.2 and 6.

- **D2.4** describes the Simile model as an event model, with hourly steps over single events or short sequences of
  events. Its aggregated indicators "can be used as inputs to the overall SD framework". Section 6.3 runs 59 WRF
  events above 50 mm/day in 11-day windows.
- **D3.4a.**
  - Section 4.3.3 calls the sub-model a statistical characterisation of pluvial flooding, calibrated against SFINCS
    for prescribed rain events.
  - Section 5.2 uses it "with the sole purpose of representing the functional dependencies between precipitation
    extremes and flood depth" on the 59 WRF events. Sponge-city settings have no significant effect.
  - For the link to the SD model, D3.4a proposes flood risk as probability of occurrence times damage, because the
    probability "is a continuous and conserved variable" that an SD model can carry (section 5.2).
  - All events fall into the lowest damage class, so damage is set qualitatively to 0.2 for baseline events and
    0.4 for future extremes (section 5.2.2).
  - The integrated pathway of section 6 leaves coastal flooding out.
  - Neither D2.4 nor D3.4a describes an annual design event.
- **Decision.** The annual coupling is a decision of the Python implementation. Each model year runs one design event,
  scaled by `rain_scale`, and maps its volume to flooded areas through the SFINCS volume-area curve (or a risk table).
  It departs from the probability-times-damage route that D3.4a proposes. It is recorded with its reason in
  `docs/flooding.md`, section "Decision: annual coupling (Python implementation)".
- **Paper wording (Section 7.1).** "D2.4 and D3.4a describe the flooding sub-model as an event model, run over
  single events or short event sequences and applied to an ensemble of 59 WRF rain events to relate precipitation
  extremes to water depth; D3.4a proposes to pass flood risk to the SD model as probability of occurrence times
  damage. The coupling to the annual integrated model is a choice of the Python implementation: each model year runs
  one design event, scaled by the change of the annual maximum precipitation of the climate driver, and the event
  volume is mapped to flooded areas through the volume-area relation of the SFINCS runs."

## City dashboards (only if the paper covers them)

Dashboard repository, decisions K43 to K49 in `docs/decisions.md`. SD pin `ec5cad6` (K46), regsim pin `0c7fb60`
(K48: the stable y axis leaves charts with categories on the y axis or several y axes alone; before, the overview of
Tallinn, Naples and South Westphalia failed). K47: Granollers climate driver from ISIMIP3b (renumbered from K42 at
the merge). K49: help texts of the supply and land-sink charts (net import as an annual balance, district heat of all
sectors against household space heating, the CLUMondo baseline of the land sink); no results change. Naples hard target 2050
195 kt (the pathway residual is 194.9 kt, K43). New stacked charts of the power, district-heat and household
space-heating supply by source, with net import as a line (K44, K45). Tallinn response band and all backcasts
recomputed (`cities/*/docs/backcast.md`); after K46 they are unchanged except a margin of 1e-5 in the South
Westphalia least-effort solution. Several backcast solvers stop at their iteration limit with every target met
(Tallinn least effort, South Westphalia closest to the pathway, Naples least effort within its shortfall of 0.1 kt).

## Possible next steps (after publication)

**Response band beyond the mobility levers.** The response band of the city dashboards (weak / strong reaction of
people, decisions K19, K27, K33) covers the eight ABM light mobility measures only: its ends replace the mobility
lever factors (`knowing_dash.response.with_band`). Planned as a work package of its own after publication:

1. Scope: levers whose effect depends on decisions of households. First the fleet transformation (EV), then
   refurbishment and efficiency and the heating switch. Levers of firms (industry, freight) and of implementation by
   the city or utilities (supply, trees, unsealing, flooding infrastructure) stay out of the response band; an
   implementation band is not planned.
2. EV, close to D1.3: the SD model already scales the EV gap between reference and pathway with the
   population-weighted compliance with a combustion-car sales ban per coping type (`MobilityConfig.
   ev_ban_compliance_by_type`, D3.3 Table 30, from 0.116 to 0.701), relative to the 2019 coping-type distribution. The
   factor is 1 as long as the distribution stays as in 2019; no demonstrator sets a distribution for 2050
   (`coping_type_distribution_2050`). The band ends would use the coping-type distributions of the other
   demonstrators' surveys, as the mobility band uses their transferred effects ("what if people here responded as
   in city X"), not the extreme single types. The behaviour sub-model has a second set of compliance shares
   (`behaviour_responses.csv`, `ECar.Ban` from 0.049 to 0.187, plus `ECar.subsedies`); which of the two sets the band
   uses is to be decided with D1.3.
3. Buildings: no intervention of the behaviour sub-model; a realisation factor of refurbishment (rebound and
   prebound effects, gap between targeted and realised renovation rates) and of heat-pump uptake from a literature
   review, as for the adjustment rate.
4. Implementation in the dashboard package: an optional, generic section of the band file (factors per lever and
   band end, or coping-type distributions per band end), off by default; regression tables and a K decision follow.
   Both band ends move every lever together, which widens the band; this is stated with it.
5. Not in the dashboards yet, but covered by the behaviour data: dynamic energy pricing, air conditioning and district
   cooling, retrofitting of buildings against flooding.
