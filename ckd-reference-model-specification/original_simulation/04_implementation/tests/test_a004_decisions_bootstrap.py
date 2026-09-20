import numpy as np
from ckd_sim.bootstrap import paired_patient_cluster_bootstrap
from ckd_sim.decisions import assign_decision_state


def test_bootstrap_2000_draw_contract_and_decision_state():
    rng = np.random.default_rng(101)
    n = 120
    y = np.array([0] * 90 + [1] * 30)
    latent = y + rng.normal(scale=0.7, size=n)
    pred_x2 = 1 / (1 + np.exp(-latent))
    pred_a0 = 1 / (1 + np.exp(-(0.55 * latent + rng.normal(scale=0.4, size=n))))
    pred_l = 1 / (1 + np.exp(-(0.35 * latent + rng.normal(scale=0.5, size=n))))
    pid = np.arange(n)
    boot = paired_patient_cluster_bootstrap(
        y, {"X2": pred_x2, "A0": pred_a0, "L": pred_l}, pid,
        seed=20260824, replicates=2000, thresholds=[0.05, 0.10, 0.20],
    )
    assert boot["replicates_requested"] == 2000
    assert boot["valid_draws"] >= 1900
    state = assign_decision_state(boot, [0.05, 0.10, 0.20])
    assert state["state"] in {
        "candidate_below_A0", "metric_domains_disagree", "passes_against_L_and_A0",
        "passes_against_L_only", "passes_against_neither",
    }
