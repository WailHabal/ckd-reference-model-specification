from __future__ import annotations
from collections import Counter
from typing import Mapping, Sequence
import math
import numpy as np
from .decisions import STATES


PRIMARY_CONTRASTS = [
    "A0-L", "X0-A0", "X1-X0", "X2-X1", "A1-A0", "A2-A1",
    "proxy_interaction", "signal_interaction",
]


def mean_mcse(values: Sequence[float]) -> tuple[float | None, float | None, float | None]:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return None, None, None
    mean = float(arr.mean())
    sd = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
    mcse = float(sd / math.sqrt(arr.size)) if arr.size > 1 else None
    return mean, sd, mcse


def decision_probability_mcse(k: int, n: int) -> float:
    if n <= 0:
        return float("nan")
    p_tilde = (float(k) + 0.5) / (float(n) + 1.0)
    return float(math.sqrt(p_tilde * (1.0 - p_tilde) / float(n)))


def scenario_progress(records: Sequence[Mapping], decision_layer: bool,
                      contrast_threshold: float = 0.001,
                      oracle_threshold: float = 0.0005,
                      decision_threshold: float = 0.01) -> dict:
    valid = [r for r in records if r.get("status") == "valid"]
    contrast_rows: dict[str, list[float]] = {name: [] for name in PRIMARY_CONTRASTS}
    oracle_gaps: list[float] = []
    for record in valid:
        auroc = record["performance"]["AUROC_contrasts"]
        for name in PRIMARY_CONTRASTS:
            contrast_rows[name].append(float(auroc[name]))
        oracle_gaps.append(float(record["performance"]["oracle_adequacy"]["AUROC_O-A0"]))
    contrast_summary = {}
    for name, values in contrast_rows.items():
        mean, sd, mcse = mean_mcse(values)
        contrast_summary[name] = {"mean": mean, "sd": sd, "mcse": mcse, "pass": bool(mcse is not None and np.isfinite(mcse) and mcse <= contrast_threshold)}
    oracle_mean, oracle_sd, oracle_mcse = mean_mcse(oracle_gaps)
    oracle = {"mean": oracle_mean, "sd": oracle_sd, "mcse": oracle_mcse,
              "pass": bool(oracle_mcse is not None and np.isfinite(oracle_mcse) and oracle_mcse <= oracle_threshold)}
    decision = None
    decision_pass = True
    if decision_layer:
        counts = Counter(r["decision"]["state"] for r in valid)
        n = len(valid)
        states = {}
        for state in STATES:
            k = int(counts.get(state, 0))
            p = float(k / n) if n else float("nan")
            mcse = decision_probability_mcse(k, n)
            states[state] = {"count": k, "probability": p, "mcse": mcse,
                             "pass": bool(np.isfinite(mcse) and mcse <= decision_threshold)}
        decision_pass = all(x["pass"] for x in states.values())
        decision = {"states": states, "pass": decision_pass}
    stop = bool(valid and all(x["pass"] for x in contrast_summary.values()) and oracle["pass"] and decision_pass)
    return {
        "successful_replicates": len(valid),
        "primary_AUROC_contrasts": contrast_summary,
        "oracle_AUROC_gap": oracle,
        "decision_probabilities": decision,
        "all_precision_criteria_met": stop,
    }
