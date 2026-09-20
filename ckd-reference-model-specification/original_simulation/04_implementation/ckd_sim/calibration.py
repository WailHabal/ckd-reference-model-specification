from __future__ import annotations
from dataclasses import dataclass
from typing import Mapping, Sequence
import copy
import json
import numpy as np
from scipy.stats import qmc
from .dgp import generate_anchor, estimate_population_alpha
from .models import fit_arms
from .metrics import evaluate_predictions, risk_by_egfr_band
from .objective import objective_components, objective_rms, hard_acceptance
from .seeds import derive_seed32


@dataclass
class CalibrationResult:
    params: dict
    summary: dict
    objective: float
    acceptance: dict
    components: list[dict]


def _aggregate(rows: list[dict]) -> dict:
    arms = ["L", "A0", "X0", "X2", "O"]
    metric_names = ["AUROC", "AUPRC", "Brier", "log_loss"]
    metrics = {a: {m: float(np.mean([r["metrics"][a][m] for r in rows])) for m in metric_names} for a in arms}
    prevalence = float(np.mean([r["prevalence"] for r in rows]))
    # pool band counts across replicates for stable rates
    labels = [x["band"] for x in rows[0]["bands"]]
    bands=[]
    for label in labels:
        rr=[next(x for x in r["bands"] if x["band"]==label) for r in rows]
        n=sum(x["episodes"] for x in rr); e=sum(x["events"] for x in rr)
        bands.append({"band":label,"episodes":int(n),"events":int(e),"prevalence":float(e/n)})
    return {"metrics":metrics,"prevalence":prevalence,"risk_by_egfr_band":bands,
            "replicates":len(rows)}


def evaluate_candidate(params: Mapping[str, float], replicate_ids: Sequence[int],
                       targets: Mapping, model_cfg: Mapping, calibration_cfg: Mapping,
                       seed_cfg: Mapping, stage_namespace: str,
                       training_n: int, evaluation_n: int) -> CalibrationResult:
    params = dict(params)
    params.setdefault("n_proxy", 10); params.setdefault("n_noise", 34); params.setdefault("rho_ZS", 0.0)
    master = seed_cfg["masters"]["calibration"]
    alpha_seed = derive_seed32(master, stage_namespace, "anchor", 0, "prevalence")
    alpha = estimate_population_alpha(generate_anchor, params, float(targets["cohort"]["prevalence"]),
                                      alpha_seed, n=120_000, targets=targets)
    rows=[]
    for rid in replicate_ids:
        train_seed = derive_seed32(master, stage_namespace, "anchor", rid, "train")
        eval_seed = derive_seed32(master, stage_namespace, "anchor", rid, "evaluation")
        model_seed = derive_seed32(master, stage_namespace, "anchor", rid, "model")
        tr=generate_anchor(training_n, train_seed, params, targets, alpha=alpha)
        te=generate_anchor(evaluation_n, eval_seed, params, targets, alpha=alpha)
        bundle=fit_arms(tr,te,model_cfg,model_seed,arms=["L","A0","X0","X2","O"])
        if bundle.failures or len(bundle.predictions)!=5:
            raise RuntimeError(f"calibration fit failure: {bundle.failures}")
        met=evaluate_predictions(te.y,bundle.predictions,include_calibration=False)
        rows.append({"metrics":met,"prevalence":float(te.y.mean()),"bands":risk_by_egfr_band(te.raw_egfr,te.y)})
    summary=_aggregate(rows)
    summary["alpha"] = float(alpha)
    comps=objective_components(summary,targets,calibration_cfg)
    rms=objective_rms(comps)
    acc=hard_acceptance(summary,targets,calibration_cfg,rms)
    return CalibrationResult(params,summary,rms,acc,comps)


def sobol_candidates(bounds: Mapping[str, Mapping[str,float]], n: int, seed: int) -> list[dict]:
    names=list(bounds)
    m=int(np.ceil(np.log2(n)))
    sampler=qmc.Sobol(d=len(names),scramble=True,seed=int(seed))
    u=sampler.random_base2(m=m)[:n]
    lo=np.array([float(bounds[k]["lower"]) for k in names]); hi=np.array([float(bounds[k]["upper"]) for k in names])
    vals=qmc.scale(u,lo,hi)
    return [{k:float(v) for k,v in zip(names,row)} for row in vals]


def local_coordinate_candidates(center: Mapping[str,float], bounds: Mapping[str,Mapping[str,float]],
                                fractions=(0.18,0.09,0.045)) -> list[dict]:
    current=dict(center); out=[dict(current)]
    for frac in fractions:
        for name,b in bounds.items():
            width=(float(b["upper"])-float(b["lower"]))*frac
            for sign in (-1,1):
                c=dict(current); c[name]=min(float(b["upper"]),max(float(b["lower"]),c[name]+sign*width)); out.append(c)
    # de-duplicate exactly
    seen=set(); unique=[]
    for c in out:
        key=tuple((k,round(c[k],12)) for k in sorted(c))
        if key not in seen: seen.add(key); unique.append(c)
    return unique
