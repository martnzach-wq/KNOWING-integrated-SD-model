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
`scripts/transfer_band_analysis.py` (regsim `de03f78`, seed 20261216, 1,000 draws per variant); data in
`data/transfer_band_granollers/`. No change to `city_config.GRANOLLERS`, to the other cities or to regsim. The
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
  the 2050 car-driver share by 10.5 and 10.1 pp, parking management by 0.5 pp). A narrower band needs ABM light runs
  for Granollers or more donor cities, not another statistic; the common factor (b) and the Tallinn-Naples pairs (c)
  are not narrower.
- **Numbers for Section 6.3 and the caption** (variant (a), PI = 1, 10-90 %; current configuration in brackets):
  car-driver pkm share 2030 53.1-57.9 % (56.8 %), 2040 35.8-56.3 % (51.9 %), 2050 31.9-56.4 % (51.1 %), median of the
  draws 48.9 % in 2050; BAU 58.1 % in 2050. Total emissions 2050 28.8-34.2 kt (33.0 kt), transport emissions
  13.3-18.6 kt (17.5 kt); BAU 249.1 kt. D69 ends for comparison: 29.3-58.2 % and 28.0-34.6 kt. Caption proposal:
  "Shaded: 10-90 % range of 1,000 draws of the cross-test ratios, one per measure; dashed: median of the draws. With
  all five measures at the weak or strong end of their transfer band at once, the 2050 car-driver share would be
  58.2 % or 29.3 % and the emissions 34.6 or 28.0 kt."
- **"Large for the modal split but small for the emission pathway"** still holds: the 10-90 % range is 24.5 pp of
  car-driver share but 5.4 kt of emissions in 2050, 2.2 % of the BAU emissions; the pathway cuts the 2050 emissions
  by 86-88 % of BAU across the range. Only transport emissions depend on the band, and they are small in 2050.
- Centring the band at the median ratio (d) would raise the 2050 car-driver share to 55.0 % (33.9 kt); reported in
  `docs/transfer_band.md` only. In 8 % of the draws of (a) the cycling effect lies beyond what the lever reaches
  (the single-measure effect of cycling saturates at -6.5 %) and takes the bound.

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
