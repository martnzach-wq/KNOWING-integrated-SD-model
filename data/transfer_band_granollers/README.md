# Transfer band of Granollers (D69)

`response_band.json` is copied unchanged from knowing-city-dashboards, `cities/granollers/data/response_band.json`
(commit `e15090c` on branch `claude/kind-cerf-g4pz6m`, 12 December 2026: rerun with the donor values after the
adjustment-rate decision of 11 December 2026), written by `cities/granollers/scripts/transfer.py` with regsim
`sd_knowing.transfer_effects_weighted` (D55, D56, D69).

- `effects`: central transferred single-measure effects in 2040, as % change of car (driver) trips against the run
  without the measure (the unit of ABM light; regsim `single_measure_effect`, metric `car_trips`).
- `weak`, `strong`: ends of the measure-specific transfer band.
- `single`: the effects transferred from each donor alone.
- `cal_weak`, `cal_strong`: lever calibration factors of Granollers fitted to the band ends, with the logit scale
  and adjustment of the configuration. The central factors are those of `city_config.GRANOLLERS`.

Read by `scripts/make_paper_results.py` (variants of `paper/fig8b_granollers_car_share.csv`).

## Re-analysis of the band (paper Task D)

Written by `scripts/transfer_band_analysis.py` (seed 20261216, 1,000 draws per variant; results and regsim commit in
`docs/transfer_band.md`):

- `cross_test_ratios.csv`: ABM light effect / transferred effect (2040, % change of car trips) of each measure of
  Tallinn, Naples and South Westphalia, transferred from each other city alone (`single donor`) and from the other
  two similarity-weighted with the target left out (`weighted, leave-one-out`, the Granollers rule).
- `lever_effect_grid.csv`: single-measure effect of Granollers over 41 lever factors (0.01-100) per measure; the
  lever factor of a draw is interpolated on this grid.
- `band_draws.csv`: ratios, clipped measures and 2030/2040/2050 outcomes of every draw of variants (a)-(c).
- `band_variants.csv`: 10/50/90 % quantiles of the car-driver pkm share and the total emissions, 2030/2040/2050,
  PI = 0 and PI = 1, of every variant.
- `band_paths.csv`: pointwise quantiles of every year (car-driver and car pkm share, total and transport emissions);
  read by `scripts/make_paper_results.py`.
- `band_decomposition.csv`: one measure at its D69 end, the others central.
