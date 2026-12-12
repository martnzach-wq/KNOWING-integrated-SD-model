"""
logit_no_effect.py

Parameters of `MobilityConfig` without effect under the logit mode choice (issue #9).

Every field of each city's `MobilityConfig` is perturbed in turn (numbers x 1.5, or + 0.5 where zero; booleans
flipped; the numbers inside tuples, lists and dicts likewise), and the full model is run at PI = 0 and PI = 1.
A field has no effect when no output of any sub-model changes by more than `TOL`. The same perturbation is run
with `mode_choice = "flow"` (the pairwise-flow mode change of the Vensim model):

- "no effect under logit": no effect with the logit mode choice, an effect with the flow mode choice;
- "no effect in this configuration": no effect with either (switched off by another setting of the city);
- "not perturbed": the perturbation leaves the value unchanged (empty, None, text) or the run fails.

Used by `scripts/make_data_provenance.py` (column `effect` of `docs/data_provenance.csv`) and
`tests/test_logit_no_effect.py`.

    python scripts/logit_no_effect.py
"""

from __future__ import annotations

import copy
import dataclasses
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_model import (  # noqa: E402  (puts the model directory on sys.path)
    ROOT,
    get_city,
    run,
)
from update_golden import PKM_METHOD  # noqa: E402

import city_config as cc  # noqa: E402

CITIES = ["tallinn", "granollers", "naples", "south_westphalia"]
PIS = (0.0, 1.0)
TOL = 1e-9
SKIP = {"mode_choice"}  # the switch itself
CACHE = ROOT / "docs" / "logit_no_effect.json"
# inputs of the Granollers length and time tables (city_config._granollers_tables), rebuilt after a perturbation
DERIVED_GRANOLLERS = {"initial_trip_length_internal", "initial_trip_length_od", "initial_trip_rate",
                      "initial_travel_speed", "access_time_by_mode", "mode_specific_trip_length"}


def perturb(v):
    """Perturbed copy of a parameter value, or the value itself where nothing can be perturbed."""
    if isinstance(v, bool):
        return not v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v * 1.5 if v != 0 else 0.5
    if isinstance(v, tuple):
        return tuple(perturb(x) for x in v)
    if isinstance(v, list):
        return [perturb(x) for x in v]
    if isinstance(v, dict):
        return {k: perturb(x) for k, x in v.items()}
    return v


def _outputs(cfg) -> dict[str, np.ndarray]:
    f = run(cfg, 0.0, PKM_METHOD), run(cfg, 1.0, PKM_METHOD)
    out = {}
    for i, frames in enumerate(f):
        for name, df in frames.items():
            num = df.select_dtypes("number")
            out[f"{i}:{name}"] = num.to_numpy(dtype=float)
    return out


def _changed(a: dict, b: dict) -> bool:
    for k in a:
        if a[k].shape != b[k].shape:
            return True
        d = np.abs(np.nan_to_num(a[k]) - np.nan_to_num(b[k]))
        if d.size and float(d.max()) > TOL:
            return True
    return False


def _with(city: str, mode_choice: str, field: str | None = None):
    c = get_city(city)
    m = copy.deepcopy(c.mobility)
    m.mode_choice = mode_choice
    if field is not None:
        setattr(m, field, perturb(getattr(m, field)))
        if city == "granollers" and field in DERIVED_GRANOLLERS:
            m.trip_length_by_mode, m.travel_time_by_mode = cc._granollers_tables(m)
    return dataclasses.replace(c, mobility=m)


@lru_cache(maxsize=None)
def _base(city: str, mode_choice: str) -> dict:
    return _outputs(_with(city, mode_choice))


def effect(city: str, field: str, mode_choice: str) -> bool | None:
    """True: the perturbation changes an output; False: it does not; None: not perturbed."""
    v = getattr(get_city(city).mobility, field)
    if perturb(v) == v:
        return None
    try:
        return _changed(_base(city, mode_choice), _outputs(_with(city, mode_choice, field)))
    except Exception:  # noqa: BLE001 -- a perturbation the model does not accept counts as not perturbed
        return None


def classify(city: str, field: str) -> str:
    logit = effect(city, field, "logit")
    if logit is None:
        return "not perturbed"
    if logit:
        return "effect"
    flow = effect(city, field, "flow")
    return "no effect under logit" if flow else "no effect in this configuration"


def scan() -> dict[str, dict[str, str]]:
    """{city: {field: class}} for the cities with the logit mode choice."""
    out = {}
    for city in CITIES:
        if get_city(city).mobility.mode_choice != "logit":
            continue
        out[city] = {f.name: classify(city, f.name) for f in dataclasses.fields(get_city(city).mobility)
                     if f.name not in SKIP}
    return out


def load() -> dict[str, dict[str, str]]:
    """The scan as written by `main` (docs/logit_no_effect.json); the scan takes a few minutes."""
    return json.loads(CACHE.read_text(encoding="utf-8"))


def main() -> int:
    s = scan()
    CACHE.write_text(json.dumps(s, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    for city, fields in s.items():
        for kind in ("no effect under logit", "no effect in this configuration"):
            names = sorted(k for k, v in fields.items() if v == kind)
            print(f"{city}: {kind} ({len(names)}): {', '.join(names)}")
    print(f"-> {CACHE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
