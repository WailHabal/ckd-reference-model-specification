import numpy as np
from ckd_sim.dgp import baseline_shape, generate_mechanistic, population_alpha_mechanistic


def test_frozen_shape_moments_and_asymmetry():
    rng = np.random.default_rng(20260824)
    z = rng.normal(size=600_000)
    for name in ["second_Hermite", "asymmetric_U", "monotonic_saturation"]:
        g = baseline_shape(z, name)
        assert abs(g.mean()) < 0.006
        assert abs(g.std() - 1.0) < 0.008
    asym = baseline_shape(np.array([-2.0, 2.0]), "asymmetric_U")
    assert asym[0] != asym[1]
    mono = baseline_shape(np.linspace(-4, 4, 1000), "monotonic_saturation")
    assert np.all(np.diff(mono) > 0)


def test_missingness_contract_and_population_alpha():
    params = {
        "lambda": 0.55, "gamma": 0.5, "baseline_shape": "second_Hermite",
        "theta_age": 0.2, "theta_sex": 0.1, "sex_prevalence": 0.3482142857,
        "beta": 0.4, "rho_P": 0.0, "rho_ZS": 0.0, "rho_W": 0.8,
        "n_proxy": 10, "n_noise": 34,
    }
    alpha = population_alpha_mechanistic(params, 0.11117511520737328)
    params_mcar = {**params, "missingness": "empirical_like_MCAR", "missingness_target_rate": 0.20}
    mcar = generate_mechanistic(120_000, 1234567890123, params_mcar, 0.11117511520737328, alpha=alpha)
    panel = np.column_stack([mcar.proxy, mcar.noise, mcar.signal])
    assert abs(np.isnan(panel).mean() - 0.20) < 0.004
    assert not np.isnan(mcar.baseline).any()
    assert not np.isnan(mcar.age_std).any()
    assert not np.isnan(mcar.sex).any()

    params_mar = {**params, "missingness": "baseline_dependent_MAR", "missingness_target_rate": 0.20, "missingness_mar_slope": 0.8}
    mar = generate_mechanistic(120_000, 9876543210123, params_mar, 0.11117511520737328, alpha=alpha)
    mar_panel = np.column_stack([mar.proxy, mar.noise, mar.signal])
    row_rate = np.isnan(mar_panel).mean(axis=1)
    assert abs(np.isnan(mar_panel).mean() - 0.20) < 0.004
    assert np.corrcoef(row_rate, mar.z)[0, 1] > 0.30
    assert abs(mar.p_true.mean() - 0.11117511520737328) < 0.002
