# Transfer band of Granollers (D69)

`response_band.json` is copied unchanged from knowing-city-dashboards, `cities/granollers/data/response_band.json`
(commit `e15090c` on branch `claude/kind-cerf-g4pz6m`, 12 December 2026: rerun with the donor values after the
adjustment-rate decision of 11 December 2026), written by `cities/granollers/scripts/transfer.py` with regsim
`sd_knowing.transfer_effects_weighted` (D55, D56, D69).

- `effects`: central transferred single-measure effects on the car-driver pkm share in 2040 (pp).
- `weak`, `strong`: ends of the measure-specific transfer band.
- `single`: the effects transferred from each donor alone.
- `cal_weak`, `cal_strong`: lever calibration factors of Granollers fitted to the band ends, with the logit scale
  and adjustment of the configuration. The central factors are those of `city_config.GRANOLLERS`.

Read by `scripts/make_paper_results.py` (variants of `paper/fig8b_granollers_car_share.csv`).
