"""Joint refit of the transport calibration with a bounded adjustment rate (smoothing study, variants C2 and C1 + C2).

Runs regsim ``sd_knowing.recalibrate_joint`` (branch ``claude/amazing-albattani-91kpjq``, commit ``44c471d``,
``src/regsim/causal/sd_knowing.py``) for Tallinn, Naples and South Westphalia on the ABM light exports
(``abm_light_targets``), from the configured values, with the default bounds and weights of that function except
the adjustment rate:

- ``control``: interpolation ``linear``, adjustment rate 0.02 to 1.0 (the bounds of the configured fit);
- ``c2``: interpolation ``linear``, adjustment rate 0.02 to 0.5;
- ``c1_c2``: interpolation ``pchip``, adjustment rate 0.02 to 0.5.

In South Westphalia the road-pricing and cycling factors were refitted alone after the joint fit (``city_config.py``);
a joint refit would return them to the bound 0.01, so they are held at their configured values (``HELD``), and so is
the logit scale, since only the products of scale and factor are identified (``SCALE_HELD``).

The fits start from the configuration before the decision of 11 December 2026 (``PRE_DECISION``); the fitted values
go to ``docs/smoothing_refits.json`` for ``scripts/make_smoothing_report.py``.

Usage: python scripts/refit_smoothing.py --regsim PATH/TO/regsim/src [--workers 4]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "smoothing_refits.json"
ABM_FILES = {
    "tallinn": "abm_light_tallinn.csv",
    "naples": "abm_light_naples.csv",
    "south_westphalia": "abm_light_swf.csv",
}
VARIANTS = {"control": ("linear", 1.0), "c2": ("linear", 0.5), "c1_c2": ("pchip", 0.5)}
ADJUSTMENT_MIN = 0.02  # lower bound of the adjustment rate in recalibrate_joint
# factors refitted alone after the joint fit (author decisions, city_config.py): held at their configured values by
# leaving their single-measure effects out of the fit
HELD = {"south_westphalia": ("road pricing", "cycling optimisation")}
# with factors held, the logit scale is held too: only the products scale x factor are identified, so a free scale
# would change the effect of the held levers
SCALE_HELD = {"south_westphalia"}
# transport parameters before the author decision of 11 December 2026 (adjustment rate at most 0.5, adopted after this
# study): the study runs from these values, so that it reproduces the basis of the decision
PRE_DECISION = {
    "TALLINN": {"logit_adjustment": 0.6973},
    "NAPLES": {
        "logit_scale": 0.0394,
        "logit_adjustment": 1.0,
        "lever_calibration": {
            "capacity": 0.526,
            "parking": 10.793,
            "area_toll": 0.257,
            "road_pricing": 4.522,
            "cycling": 100.0,
            "pt_traveltime": 1.193,
            "distance": 0.319,
            "car_passenger": 5.158,
        },
    },
    "SOUTH_WESTPHALIA": {"logit_adjustment": 1.0},
    # transfer from the donor values before the decision (rerun on 12 December 2026)
    "GRANOLLERS": {
        "logit_scale": 0.1841,
        "logit_adjustment": 0.7789,
        "lever_calibration": {
            "capacity": 0.468,
            "parking": 2.217,
            "road_pricing": 0.793,
            "cycling": 1.215,
            "pt_traveltime": 0.663,
            "car_passenger": 0.758,
            "street_green": 0.0,
        },
    },
}


def install_pre_decision(city_config) -> None:
    """Replace the transport parameters of the configured cities in ``city_config`` by PRE_DECISION."""
    import copy
    import dataclasses

    for name, values in PRE_DECISION.items():
        cfg = getattr(city_config, name)
        mob = copy.copy(cfg.mobility)
        for k, v in values.items():
            setattr(mob, k, v)
        setattr(city_config, name, dataclasses.replace(cfg, mobility=mob))


def fit(regsim: str, city: str, variant: str) -> dict:
    sys.path[:0] = [regsim, str(ROOT)]
    from regsim.causal import sd_knowing as sk

    import interpolation

    mode, adj_max = VARIANTS[variant]
    model = sk.load(ROOT)
    install_pre_decision(model.city_config)
    path, effects = sk.abm_light_targets(ROOT / "abm_base_year" / ABM_FILES[city])
    held = HELD.get(city, ())
    effects = effects[[ms not in held for ms, _ in effects.index]]
    t = time.time()
    kw = {}
    if city in SCALE_HELD:
        s = model.city(city).mobility.logit_scale
        kw["logit_scale_bounds"] = (s * (1 - 1e-9), s * (1 + 1e-9))
    with interpolation.mode(mode):
        r = sk.recalibrate_joint(model, city, path, effects, adjustment_bounds=(ADJUSTMENT_MIN, adj_max), **kw)
    return {
        "city": city,
        "variant": variant,
        "interpolation": mode,
        "adjustment_bounds": [ADJUSTMENT_MIN, adj_max],
        "held_measures": list(held),
        "logit_scale_held": city in SCALE_HELD,
        "seconds": round(time.time() - t, 1),
        "params": dict(zip(r["parameter"], map(float, r["value"]), strict=True)),
        "loss_pathway": r.attrs["loss_pathway"],
        "loss_effects": r.attrs["loss_effects"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--regsim", required=True, help="path to regsim's src directory")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--cities", nargs="*", default=list(ABM_FILES), help="refit only these; keep the others' fits")
    args = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    regsim = str(Path(args.regsim).resolve())
    commit = subprocess.run(["git", "-C", regsim, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    jobs = [(c, v) for c in args.cities for v in VARIANTS]
    with ProcessPoolExecutor(args.workers) as ex:
        fits = list(ex.map(fit, [regsim] * len(jobs), *zip(*jobs, strict=True)))
    for f in fits:
        print(
            f"{f['city']:17s} {f['variant']:8s} adjustment {f['params']['logit_adjustment']:.3f} "
            f"loss {f['loss_pathway']:.5f} / {f['loss_effects']:.5f} ({f['seconds']} s)"
        )
    if OUT.exists():
        kept = [f for f in json.loads(OUT.read_text())["fits"] if f["city"] not in args.cities]
        fits = sorted(kept + fits, key=lambda f: (list(ABM_FILES).index(f["city"]), list(VARIANTS).index(f["variant"])))
    out = {
        "regsim_commit": commit.stdout.strip() or None,
        "function": "regsim.causal.sd_knowing.recalibrate_joint",
        "fits": fits,
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"-> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
