from __future__ import annotations
from typing import Mapping, Sequence


STATES = [
    "candidate_below_A0",
    "metric_domains_disagree",
    "passes_against_L_and_A0",
    "passes_against_L_only",
    "passes_against_neither",
]


def _favourable(interval: Mapping[str, float]) -> bool:
    return float(interval["lower"]) > 0.0


def _adverse(interval: Mapping[str, float]) -> bool:
    return float(interval["upper"]) < 0.0


def assign_decision_state(bootstrap: Mapping, thresholds: Sequence[float], worthwhileness: float = 0.020) -> dict:
    intervals = bootstrap["intervals"]
    auroc_l = intervals["AUROC_X2-L"]
    auroc_a0 = intervals["AUROC_X2-A0"]
    pass_l = float(auroc_l["point"]) >= float(worthwhileness) and float(auroc_l["lower"]) > 0.0
    pass_a0 = float(auroc_a0["point"]) >= float(worthwhileness) and float(auroc_a0["lower"]) > 0.0

    auprc_fav = _favourable(intervals["AUPRC_X2-A0"])
    auprc_adv = _adverse(intervals["AUPRC_X2-A0"])
    proper_fav = _favourable(intervals["Brier_oriented_X2-A0"]) and _favourable(intervals["log_loss_oriented_X2-A0"])
    proper_adv = _adverse(intervals["Brier_oriented_X2-A0"]) and _adverse(intervals["log_loss_oriented_X2-A0"])
    nb_intervals = [intervals[f"NB{threshold:g}_X2-A0"] for threshold in thresholds]
    nb_fav = sum(_favourable(x) for x in nb_intervals) >= 2
    nb_adv = sum(_adverse(x) for x in nb_intervals) >= 2
    favourable_domains = int(auprc_fav) + int(proper_fav) + int(nb_fav)
    adverse_domains = int(auprc_adv) + int(proper_adv) + int(nb_adv)

    candidate_below = float(auroc_a0["point"]) < 0.0
    disagreement = ((pass_a0 and adverse_domains >= 1)
                    or ((not pass_a0) and favourable_domains == 3)
                    or (pass_a0 and not pass_l))
    if candidate_below:
        state = "candidate_below_A0"
    elif disagreement:
        state = "metric_domains_disagree"
    elif pass_l and pass_a0:
        state = "passes_against_L_and_A0"
    elif pass_l and not pass_a0:
        state = "passes_against_L_only"
    else:
        state = "passes_against_neither"
    return {
        "state": state,
        "pass_L_AUROC": bool(pass_l),
        "pass_A0_AUROC": bool(pass_a0),
        "candidate_below_A0": bool(candidate_below),
        "metric_domains_disagree": bool(disagreement),
        "AUPRC_domain": "favourable" if auprc_fav else "adverse" if auprc_adv else "indeterminate",
        "proper_score_domain": "favourable" if proper_fav else "adverse" if proper_adv else "indeterminate",
        "net_benefit_domain": "favourable" if nb_fav else "adverse" if nb_adv else "indeterminate",
        "favourable_secondary_domains": favourable_domains,
        "adverse_secondary_domains": adverse_domains,
    }
