# Development record

Sources: the git history of this repository, the context handoff of June 2026 (formerly `CONTEXT_HANDOFF.md`,
summarised in [Context handoff of June 2026](#context-handoff-of-june-2026) and kept in the git history), and the
publication preparation of December 2026. Decision numbers such as D32 to D76 in the code and commit messages refer to
the decision log of the regsim repository, `docs/decisions.md` of
[martnzach-wq/CollaborativeFilteringFramework](https://github.com/martnzach-wq/CollaborativeFilteringFramework/blob/main/docs/decisions.md)
(public; merged into its `main` on 14 December 2026).

## History

| Period | Commits | Work |
|---|---|---|
| 24-25 June 2026 | `538d457`-`b432472` | Standalone Granollers model v8 (`granollers_integrated_model.py`, PI = 1, `config.json` for scenario switching). |
| 25 June 2026 | `29d7132` | Python port of the Vensim models `Submodel_Mobility_v10.mdl` and `Submodel_EnergySupply_v4.mdl` as a multi-city model (`CityConfig`); Tallinn and Granollers on one code base; four bugs fixed (see below). |
| 25 June 2026 | `946f8e5`-`bacd997` | Naples configuration from public data, Naples MAED-City input, Naples `mode_change_damping` calibrated (`calibrate_naples.py`). |
| 25-26 Nov 2026 | `27203df`-`4a73053` | Calibration inputs from the KNOWING deliverables and the South Westphalia configuration (`27203df`); microclimate sub-model from `Submodel_MicroClimate_v4.mdl` and PALM-4U (`9d3c1ea`); ABM light trip-length classes; class-R calibration (attractiveness offsets, damping) and per-intervention factors for Tallinn, Naples and South Westphalia. |
| 26 Nov 2026 | `2c6ba8e`-`4bc35fc` | Tallinn on the ABM light base year and the full ABM light scenario export; pivot-point logit mode choice (D51); Naples and South Westphalia on their ABM light exports (D52); road pricing on ABM light in-area vehicle-km (D53). |
| 26 Nov 2026 | `0277210`-`c242d4e` | Granollers on the common mechanisms (logit, cycling as perceived time, street greening with the PI; D55); mode-choice scale and lever factors transferred from Tallinn and Naples (D56). |
| 27 Nov-2 Dec 2026 | `92c76d1`-`dedef08` | Energy levers between MAED-City BAU and CETS and supply levers towards IESopt 2050 (D58); BAU EV fleet share (D59); microclimate levers (D60); external city configurations; heat-health sub-model (off for the demonstrators); single-lever multiples; PALM-4U output scale; Tallinn district heat calibrated to the 901 kt direct CO2 of 2019. |
| 4 Dec 2026 | `69189fb` onwards | Publication preparation: regression baseline, dependencies and CI, licence, README, data provenance, calibration, lever and port-verification tests, this record, citation files, paper results script. |

Up to `dedef08` (the state checked by the publication handover) the repository has 76 commits: 67 authored by
Claude (Anthropic) under the author's direction, 9 by Martin Zach, 5 of which carry a Claude co-author trailer.

## Bugs found and fixed

| Bug | Fixed in | Effect |
|---|---|---|
| Population added twice in `mobility._build_inputs` (flat base plus `_cumulative_pop_increase`, which already starts at the base) | `29d7132` | Per-resident distances unchanged (the factor cancels in the ratios); absolute trip volumes doubled, so `mode_change_damping` had been calibrated against a doubled population. Tallinn damping re-calibrated from 0.245 to 0.264. |
| Congestion speed factor computed city-wide instead of per zone, with car + car-passenger trips instead of car trips and a fixed instead of the policy-scaled network capacity (Granollers code path) | `29d7132` | Granollers car speed and mode change; not quantified separately. |
| Access times of public transport and car swapped against the v8 script (car 0.15, car passenger 0.10, PT 0.20) (Granollers code path) | `29d7132` | Public transport too attractive in Granollers; not quantified separately. |
| GC-neutral base-attractiveness calibration (`_compute_baseattr_calibration`) applied to every city; the switch `apply_cdd_baseattr_compensation` existed but was never read | `29d7132` | Granollers public transport received +2.49 attractiveness, the main cause of a PT share more than 60 % too high. Switch wired in (Tallinn on, Granollers off); Tallinn's switch had been left off and was turned on. |
| District heat: electric boilers delivered the heat-pump heat a second time | `556e322` | Heat supply and electricity demand of the boilers; not quantified in the commit. |
| Trips of the population change (Vensim `TR DemandIncreasePop`) missing in the port | after 1.0.0-rc1 | The number of trips stayed constant, so transport did not grow with the population (Tallinn transport final energy 2050 at PI = 0 9.7 % too low, Naples 6.2 % and South Westphalia 2.7 % too high; `CHANGELOG.md`). Found through a step of Vienna's transport emissions in 2022. |
| Fossil power set to zero after 10 years instead of the Vensim stock decay of a tenth per year | after 1.0.0-rc1 | Step of −283 kt in 2030 in South Westphalia's reference. |
| South Westphalia ABM light base year | `bf376bd` | Base-year split of South Westphalia corrected before its calibration (`b1f327f`). |

Findings of an earlier review, now covered by `tests/test_levers.py`: distance adaptation and road capacity
without effect in Tallinn, street greening active in BAU. All three hold no longer: distance and capacity act at
PI = 1, and every lever is neutral at PI = 0 (`docs/levers.md`).

Findings of the publication preparation (no code change; listed in `docs/data_provenance.csv`):

- With the logit mode choice, used by all four demonstrators, `mode_change_damping`, `attr_offset`,
  `attr_distinction`, `base_attr_by_mode_and_zone`, the destination weighting and blend and
  `apply_cdd_baseattr_compensation` have no effect (output differences at most 2e-16).
- Not read by the model: `spatial_structure` (metadata for the donor choice of the transfer),
  `detailed_heating_breakdown`, `has_district_heating`, `plater_pv_target_2050`; `policy_ev_adoption_adaptation`
  is interpolated but not used.
- `policy_cycling_attractiveness` has no effect where `cycling_resistance_reduction` is set (all four cities).
- Granollers: the v8 trajectories after 2019 are not reproduced by the transferred mode choice
  (`docs/calibration.md`).

## Calibration decisions

- **Mode choice.** The pairwise-flow mode change of the Vensim model, calibrated per city by class-R offsets and
  damping (D32-D38), was replaced by partial adjustment to a pivot-point logit (D51) for Tallinn, Naples and South
  Westphalia (D52) and later Granollers (D55). The logit pivots on the ABM light base year, so the base-year split
  is reproduced by construction; scale, adjustment rate, value of time and one factor per lever are fitted jointly
  to the ABM light pathway shares and single-measure effects (`docs/calibration.md`).
- **Targets.** The ABM light scenario exports replaced the earlier single targets: the Tallinn car share of 20 % in
  2050 (Vensim run, D2.4) and the Naples car share of 35 % (`calibrate_naples.py`). Both remain as strict `xfail`
  tests.
- **Granollers as transfer case.** No ABM light run exists for Granollers. Its mode-choice scale and adjustment
  are a similarity-weighted transfer from Tallinn (0.71) and Naples (0.29) (D56); value of time from HEATCO (D55).
  The v8 checkpoints are met only in 2019. The class-R state that met them (car and active modes within about
  0-9 %, PT +22 % in 2030) runs at commit `4bc35fc` with `pkm_method="mode_specific"`.
- **pkm method.** The regression baseline and all generated numbers use `pkm_method="centroid"` (ABM light trip
  lengths per zone, class and mode), decided by Martin Zach on 4 December 2026 (`CHANGELOG.md`).
- **Tallinn energy and microclimate.** District-heat boiler efficiency 0.9 and fossil emission factor of the waste
  CHP 379 t/GWh, so that direct CO2 in 2019 is 901 kt (MAED-City, D3.3); district heat reaches the IESopt state by
  2040 (D3.3 Table 6). Feature effects fitted jointly to the class levels and the within-class changes of the PALM-4U
  scenario runs (structure of the Vensim sub-model); output scale
  fitted to the PALM-4U rasters; CDD coefficient fitted to the D3.3 CDD reductions.
- **BAU.** Energy-demand groups follow the MAED-City BAU growth where `bau_growth` is set (Tallinn, Naples, South
  Westphalia) and the CETS row otherwise (Granollers). The BAU EV fleet share follows the MAED-City BAU (D59)
  where a trajectory is given; Granollers has none, so BAU and pathway share the EV curve (`docs/levers.md`).

## Licence

The code, including the Vensim models (`*.mdl`), is published under the Apache License 2.0; the data files
(`*.xlsx`, `*.csv`, `abm_base_year/`) under CC BY 4.0 (`NOTICE`). Apache-2.0 is a permissive licence that meets
the EMS requirement of freely available software, lets project partners and cities reuse the model in their own
tools (including closed decision-support tools), and adds an explicit patent grant and contribution terms that
MIT lacks; a copyleft licence (GPL-3.0) would restrict that reuse without a benefit for a research model.
CC BY 4.0 is the licence the Horizon Europe Model Grant Agreement names for open research data.

Copyright holder: AIT Austrian Institute of Technology GmbH (confirmed by Martin Zach, 4 December 2026). Partner
input data need no approval for redistribution, and CC BY 4.0 for the data is confirmed (Martin Zach, 4 December
2026). The KNOWING Consortium Agreement and Data Management Plan are available to the authors and are checked
before the release (issue #11: ownership and access rights, publication notice, licences, partner data, DMP
repository and licence, acknowledgement).

## AI assistance

Claude (Anthropic), a large language model used as a coding assistant (Claude Code), wrote most of the code and
documentation under the direction of Martin Zach, who set the tasks, supplied the data and deliverables and took
the modelling decisions. The model versions are recorded in the `Co-Authored-By` trailers of the commits.

| Part | Developed | How it was checked |
|---|---|---|
| Standalone Granollers model v8 (`granollers_integrated_model.py`) | Martin Zach (`538d457`); AI assistance not recorded in the commit | Source of the Granollers checkpoints; still runs. |
| Python port of the Mobility and Energy supply models (`mobility.py`, `energy_supply.py`, `energy_demand.py`, `city_config.py`) | with Claude (`29d7132`) | Granollers checkpoints of v8 (four bugs found this way); Tallinn car share against an earlier Vensim run. Energy supply and microclimate compared with the published Vensim models run in PySD (`docs/port_verification.md`); mobility pending (issue #5). |
| Naples configuration and calibration (June 2026) | with Claude (`946f8e5`-`bacd997`) | Superseded by the ABM light calibration (November 2026). |
| Calibration inputs, microclimate port, ABM light calibration, logit mode choice, transfer, energy and supply levers, heat-health (November-December 2026) | Claude (67 commits up to `dedef08`) | Calibration fits reported in the commit messages; checks that optional features leave the demonstrators bit-identical; unit tests (`tests/`). |
| Publication preparation (December 2026): regression baseline, CI, README, provenance, calibration, lever and port-verification tests, PySD port verification against Zenodo, Granollers fits (`scripts/fit_granollers.py`), this record, citation files, paper results script, GitHub issues #2-#12 | Claude | Regression test against the golden files after every commit; every number in the documentation generated by a script in `scripts/`; licence, copyright holder, grant number and pkm method decided by Martin Zach. |
| Repository tasks of paper draft v5 (11 December 2026): paper figures (`scripts/make_paper_figures.py`, adapted from the author's script), lever identifiability (issue #8), parameters without effect under logit (issue #9), Fig. 5 transfer-band variants, South Westphalia waste accounting and IESopt balance, references, software facts, paper facts v5 | Claude | Golden files unchanged (no model change); new tests for figures, identifiability, logit scan and references; full suite with PySD; Section 4 numbers of draft v5 recomputed by `scripts/make_paper_facts_v5.py`; configuration changes (SWF cycling factor) and the choice of figure variants left to Martin Zach. |
| Addendum to paper draft v5 (11 December 2026): South Westphalia cycling refit configured (Task A), Fig. 5 with the D69 transfer band (Task B), smoothing study with PCHIP switch, adjustment-rate refit and Vensim check (`interpolation.py`, `scripts/refit_smoothing.py`, `scripts/make_smoothing_report.py`, `docs/smoothing.md`; Task C1-C4), adjustment rate at most 0.5 configured (Task C5), Granollers transfer rerun with these donor values (knowing-city-dashboards) | Claude | Golden-file changes explained in `CHANGELOG.md`; PCHIP switch tested and left off; refits via regsim `recalibrate_joint`; the study reproduces from the configuration before the decision; configuration decisions by Martin Zach. |
| Review of the AI-written code and text by the author | Martin Zach | TODO (Martin Zach): state which parts were reviewed and how (issue #10). |

## Context handoff of June 2026

The handoff written after the port of June 2026 (`CONTEXT_HANDOFF.md`, removed in the publication preparation;
see the git history) recorded the following state. Statements that no longer hold are corrected in brackets.

- Tallinn and Granollers run through one code base (`CityConfig`); Granollers was migrated from the standalone v8
  script, whose `REF_MOB` and `V4_EM` checkpoints were the validation target. "Naples is not migrated" and
  "Naples: not started". [Corrected: Naples was configured the same day (`946f8e5`) and South Westphalia on
  25 November 2026 (`27203df`); all four demonstrators are fully configured, and Tallinn, Naples and South
  Westphalia are calibrated on their ABM light exports, Granollers is a transfer case.]
- Validation then: Tallinn reached a car share of about 20 % in 2050 at PI = 1 and stayed near its 2019 state up
  to about 2023 in BAU. Granollers with `mode_change_damping` 0.84 (grid search over 5 years and 3 modes): car and
  active modes within about 0-9 %, PT +21 % in 2030, electricity-only emissions within 0.3 % in 2019 and about
  7 kt apart in 2050. [Superseded by the ABM light calibration and the transfer; current values in
  `docs/calibration.md`.]
- Open items then: the Granollers PT overshoot (possibly from `config.json` switches, which were not available);
  Naples [done]; a two-city dashboard [not part of the publication preparation]; a city argument for `run_tallinn_integrated.py` [done:
  `scripts/run_model.py`].
- Calibration constants then: `mode_change_damping` Tallinn 0.264, Granollers 0.84;
  `apply_cdd_baseattr_compensation` Tallinn on, Granollers off [both without effect under the logit mode choice];
  Tallinn EV share 85 % in 2050 at PI = 1 with BAU damping from a 2026 pivot [now 80 % at PI = 1 (`6fb0112`) and
  the MAED-City BAU share in BAU (D59)]; Granollers EV share 80 % in 2050 from the v8 script, one curve for both
  scenarios [unchanged].
