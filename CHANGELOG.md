# Changelog

All changes of model behaviour or of the golden files in `tests/golden/` are listed here with their reason.

## Unreleased

### Added

- `scripts/make_paper_results.py`: data behind the paper figures (`paper/*.csv`) and quick-look plots.
- `scripts/port_verification.py`, `tests/test_port_verification.py`, `docs/port_verification.md`: the published
  Zenodo Vensim models run with PySD against the port; `pysd` added to `requirements-dev.txt`.
- `scripts/fit_granollers.py` and `paper/granollers_recalibration.csv`: fits of the Granollers logit to the v8
  checkpoints (not used in any configuration).
- `behaviour_responses.csv`, decoded from `Responses.vdfx` of the Behaviour sub-model by
  `scripts/decode_responses_vdfx.py`, with `tests/test_behaviour_responses.py`.

### Changed

- Zenodo citations use concept DOIs (all versions); `docs/port_verification.md` states the version compared (1.0).

No change of model behaviour or golden files.

## 0.9.0 - 2026-12-04

State after the publication preparation (tasks 1-9 of the handover of 4 December 2026). Not tagged; the release
follows once the paper's numbers are final. Model code as at `dedef08`.

### Added

- `scripts/run_model.py` (one CSV per sub-model for any demonstrator and PI) and the regression baseline
  `tests/golden/` with `tests/test_regression.py`; `run_tallinn_integrated.py` is a thin wrapper.
- `requirements-dev.txt`, `pyproject.toml`, GitHub Actions workflow (Python 3.11 and 3.13).
- `LICENSE` (Apache-2.0) and `NOTICE` (data under CC BY 4.0).
- Rewritten README with a generated results table (`scripts/make_results_table.py`).
- `docs/data_provenance.csv` (`scripts/make_data_provenance.py`).
- `tests/test_calibration_targets.py` and `docs/calibration.md` (`scripts/calibration_targets.py`,
  `scripts/make_calibration_report.py`).
- `tests/test_levers.py` and `docs/levers.md` (`scripts/lever_effects.py`).
- `tests/test_port_verification.py` and `docs/port_verification.md` (`scripts/port_verification.py`).
- `docs/development.md` (replaces `CONTEXT_HANDOFF.md`), `CITATION.cff`, `.zenodo.json`, this changelog.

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
