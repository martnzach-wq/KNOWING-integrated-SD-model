"""
microclimate_fit_tallinn.py

Estimators of the Tallinn microclimate coefficients compared (paper Task F, docs/handover_paper.md):

- "within": class fixed effects, the within-class changes 2019 -> 2030/2040/2050 (the estimator before Task F);
- "pooled": the structure of Submodel_MicroClimate_v4.mdl, one shift per output and no class effects, all classes
  and years, weights = class share of the city area;
- "joint": the pooled equations and the within-class changes together (change weight 1);
- "vensim": the lambda of the published Vensim calibration (mc1.cin, Zenodo 10.5281/zenodo.18420255), not refitted.

For each estimator: lambda per feature and output; the fit to the class levels 2019 (weighted RMSE and R2) and to the
class changes 2030/2040/2050 (weighted RMSE); the output scale fitted to the PALM-4U means within the city boundary
(data/microclimate_checks_tallinn/city_means.csv, the values of calibration_targets.PALM_DT unrounded; least
squares over the three years) and the largest deviation from them; the
cross-calibrated beta; and, with the scale applied, the contributions by feature (PI = 1 and BAU), the CDD and the
car pkm share, emissions and final energy of Tallinn.

Writes data/microclimate_fit_tallinn/{coefficients,fit_quality,city_means,contributions,consequences}.csv.
Run (repository root): python scripts/microclimate_fit_tallinn.py
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import microclimate as mcm  # noqa: E402
from city_config import TALLINN  # noqa: E402
from make_paper_results import tallinn_microclimate  # noqa: E402
from run_model import run  # noqa: E402

OUT = ROOT / "data" / "microclimate_fit_tallinn"
METHODS = ("within", "pooled", "joint", "vensim")
# published Vensim calibration of Submodel_MicroClimate_v4.mdl: mc1.cin of the microclimate sub-model, version 1
# (Zenodo 10.5281/zenodo.18420255); [sealed area, buildings, young trees, mature trees]
VENSIM_LAM = {"tmax": [0.0137943, 0.0184623, -0.00140281, -0.0448671],
              "tmin": [0.0202739, 0.0179959, -0.00368548, -0.00451301]}
YEARS = mcm.CAL_YEARS[1:]


def fit_quality(data: mcm.MicroclimateData, fit: mcm.MicroclimateFit, method: str) -> list[dict]:
    rows = []
    n_f = len(mcm.FEATURES)
    for o in mcm.OUTPUTS:
        t = data.temp[o]
        lam = fit.lam[o]
        # level fit 2019 of the Vensim structure: one shift per output (weighted mean of the residual)
        pred = data.uf[:, :, 0] @ lam
        shift = np.average(t[:, 0] - pred, weights=data.area)
        res = t[:, 0] - shift - pred
        tot = t[:, 0] - np.average(t[:, 0], weights=data.area)
        rows.append({"method": method, "output": o, "measure": "2019 class levels, weighted RMSE (K)",
                     "value": float(np.sqrt(np.average(res**2, weights=data.area)))})
        rows.append({"method": method, "output": o, "measure": "2019 class levels, weighted R2",
                     "value": float(1 - np.average(res**2, weights=data.area) / np.average(tot**2, weights=data.area))})
        for j, y in enumerate(YEARS, start=1):
            d_pred = (data.uf[:, :, j] - data.uf[:, :, 0]) @ lam
            d_obs = t[:, j] - t[:, 0]
            rows.append({"method": method, "output": o, "measure": f"class changes {y}, weighted RMSE (K)",
                         "value": float(np.sqrt(np.average((d_pred - d_obs) ** 2, weights=data.area)))})
        assert len(lam) == n_f
    return rows


def city_change(data: mcm.MicroclimateData, lam: np.ndarray) -> np.ndarray:
    """Area-weighted change of the full pathway against 2019, 2030/2040/2050 (K)."""
    return np.array([np.average((data.uf[:, :, j] - data.uf[:, :, 0]) @ lam, weights=data.area)
                     for j in range(1, len(mcm.CAL_YEARS))])


def lam_of(data: mcm.MicroclimateData, method: str) -> mcm.MicroclimateFit:
    if method == "vensim":
        lam = {o: np.array(v) for o, v in VENSIM_LAM.items()}
        return mcm.MicroclimateFit(data, lam, {o: data.temp[o][:, 0] - data.uf[:, :, 0] @ lam[o] for o in lam})
    return mcm.calibrate(data, method)


def city_for(method: str, scale: dict):
    fit = "within" if method == "vensim" else method
    mc = dataclasses.replace(TALLINN.microclimate, fit_method=fit, change_weight=1.0, output_scale=scale,
                             lam=VENSIM_LAM if method == "vensim" else {})
    return dataclasses.replace(TALLINN, microclimate=mc)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = mcm.load_calibration(TALLINN.microclimate.calibration_csv)
    # PALM-4U means within the city boundary (scripts/microclimate_checks_tallinn.py; PALM_DT rounds them)
    cm = pd.read_csv(ROOT / "data" / "microclimate_checks_tallinn" / "city_means.csv")
    cm = cm[(cm.source == "rasters, city") & (cm.year > 2019)].sort_values("year")
    palm = {o: cm[cm.output == o].change_K.to_numpy() for o in mcm.OUTPUTS}
    coef, quality, means, contrib, cons = [], [], [], [], []
    for method in METHODS:
        fit = lam_of(data, method)
        quality += fit_quality(data, fit, method)
        scale = {}
        for o in mcm.OUTPUTS:
            un = city_change(data, fit.lam[o])
            target = palm[o]
            scale[o] = round(float(un @ target / (un @ un)), 3)
            for j, y in enumerate(YEARS):
                means.append({"method": method, "output": o, "year": y, "palm_city_K": target[j],
                              "model_unscaled_K": un[j], "scale": scale[o], "model_K": scale[o] * un[j],
                              "deviation_K": scale[o] * un[j] - target[j]})
            coef.append({"method": method, "output": o, **dict(zip(mcm.FEATURES, fit.lam[o], strict=True)),
                         "scale": scale[o], **{f"{f} x scale": v * scale[o]
                                               for f, v in zip(mcm.FEATURES, fit.lam[o], strict=True)}})
        city = city_for(method, scale)
        contrib.append(tallinn_microclimate(city).assign(method=method))
        r = mcm.run_microclimate(city, 1.0)
        beta = r["beta"]
        for y, t in mcm.TALLINN_CDD_REDUCTION.items():
            means.append({"method": method, "output": "CDD reduction (%)", "year": y, "palm_city_K": 100 * t,
                          "model_unscaled_K": np.nan, "scale": np.nan,
                          "model_K": float(-100 * beta * r["dT_mean"][y - 2019]),
                          "deviation_K": float(-100 * beta * r["dT_mean"][y - 2019]) - 100 * t})
        for pi, label in ((0.0, "BAU"), (1.0, "PI = 1")):
            f = run(city, pi)
            mc, mob, ed, es = f["microclimate"], f["mobility"], f["energy_demand"], f["energy_supply"]
            for y in (2030, 2040, 2050):
                cons.append({"method": method, "scenario": label, "year": y, "beta": beta, "cdd": mc.cdd[y],
                             "car_pkm_share": mob["centroid.modal_split.car"][y]
                             + mob["centroid.modal_split.car passenger"][y],
                             "emissions_total_kt": es.total_emissions_kt[y],
                             "emissions_territorial_kt": es.total_emissions_kt[y] - es.em_elec_imp[y],
                             "final_energy_gwh": ed.total_final_energy[y]})
    pd.DataFrame(coef).round(5).to_csv(OUT / "coefficients.csv", index=False)
    pd.DataFrame(quality).round(4).to_csv(OUT / "fit_quality.csv", index=False)
    pd.DataFrame(means).round(4).to_csv(OUT / "city_means.csv", index=False)
    c = pd.concat(contrib, ignore_index=True)
    c = c[c.year.isin([2030, 2040, 2050])]
    c.round(4).to_csv(OUT / "contributions.csv", index=False)
    cons = pd.DataFrame(cons)
    cons.round(6).to_csv(OUT / "consequences.csv", index=False)
    pd.set_option("display.width", 220)
    print(pd.DataFrame(coef).round(4).to_string(index=False))
    print(pd.DataFrame(quality).pivot_table(index=["measure"], columns=["method", "output"], values="value").round(3))
    print(pd.DataFrame(means).round(3).to_string(index=False))
    print(cons.round(4).to_string(index=False))

if __name__ == "__main__":
    main()
