from __future__ import annotations
from dataclasses import dataclass
from typing import Mapping, Optional
import numpy as np
from scipy.special import expit
from scipy.stats import norm
from scipy.interpolate import PchipInterpolator
from scipy.special import logit
from numpy.polynomial.hermite import hermgauss
from .seeds import child_seed64


@dataclass
class SimData:
    baseline: np.ndarray
    z: np.ndarray
    age_std: np.ndarray
    sex: np.ndarray
    proxy: np.ndarray
    noise: np.ndarray
    signal: np.ndarray
    w: np.ndarray
    y: np.ndarray
    p_true: np.ndarray
    alpha: float
    raw_egfr: Optional[np.ndarray] = None
    raw_age: Optional[np.ndarray] = None
    oracle_terms: Optional[np.ndarray] = None


def h2(z: np.ndarray) -> np.ndarray:
    return (np.square(z) - 1.0) / np.sqrt(2.0)


def h3(z: np.ndarray) -> np.ndarray:
    return (np.power(z, 3) - 3.0 * z) / np.sqrt(6.0)


def baseline_shape(z: np.ndarray, name: str = "second_Hermite") -> np.ndarray:
    """Return the frozen A-004 baseline-shape basis."""
    key = str(name)
    if key == "second_Hermite":
        return h2(z)
    if key == "asymmetric_U":
        weight = 0.35
        return (h2(z) + weight * h3(z)) / np.sqrt(1.0 + weight**2)
    if key == "monotonic_saturation":
        return np.tanh(z) / 0.6279287303491069
    raise ValueError(f"unknown baseline shape: {key}")


def solve_intercept(eta_without_intercept: np.ndarray, target_prevalence: float,
                    lower: float = -15.0, upper: float = 5.0,
                    tol: float = 1e-10, max_iter: int = 250) -> float:
    eta = np.asarray(eta_without_intercept, dtype=float)
    lo, hi = float(lower), float(upper)
    for _ in range(max_iter):
        mid = (lo + hi) / 2.0
        p = float(expit(mid + eta).mean())
        if p < target_prevalence:
            lo = mid
        else:
            hi = mid
        if hi - lo <= tol:
            break
    return (lo + hi) / 2.0


def _panel(rng: np.random.Generator, z: np.ndarray, w: np.ndarray,
           n_proxy: int, n_noise: int, rho_p: float, rho_zs: float,
           rho_w: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if not (0.0 <= abs(rho_p) <= 1.0):
        raise ValueError("rho_P must have absolute value <=1")
    if rho_zs**2 + rho_w**2 >= 1.0:
        raise ValueError("rho_ZS^2 + rho_W^2 must be <1")
    proxy_eps = rng.normal(size=(z.size, n_proxy))
    proxy = rho_p * z[:, None] + np.sqrt(max(0.0, 1.0 - rho_p**2)) * proxy_eps
    noise = rng.normal(size=(z.size, n_noise))
    signal_eps = rng.normal(size=z.size)
    signal = rho_zs * z + rho_w * w + np.sqrt(1.0 - rho_zs**2 - rho_w**2) * signal_eps
    return proxy, noise, signal


def _eta(params: Mapping[str, float], z: np.ndarray, age_std: np.ndarray,
         sex: np.ndarray, w: np.ndarray, latent_u: Optional[np.ndarray] = None) -> np.ndarray:
    eta = (
        float(params["lambda"]) * z
        + float(params["gamma"]) * baseline_shape(z, str(params.get("baseline_shape", "second_Hermite")))
        + float(params.get("theta_age", 0.0)) * age_std
        + float(params.get("theta_sex", 0.0)) * sex
        + float(params.get("beta", 0.0)) * w
    )
    tau_u = float(params.get("tau_U", 0.0))
    if tau_u != 0.0:
        if latent_u is None:
            raise ValueError("latent_u is required when tau_U != 0")
        eta = eta + tau_u * latent_u
    return eta


def generate_mechanistic(n: int, seed: int, params: Mapping[str, float],
                         prevalence: float, alpha: Optional[float] = None,
                         generate_y: bool = True) -> SimData:
    rng = np.random.default_rng(seed)
    z = rng.normal(size=n)
    age_std = rng.normal(size=n)
    sex = rng.binomial(1, float(params.get("sex_prevalence", 0.3482142857)), size=n).astype(float)
    w = rng.normal(size=n)
    latent_u = rng.normal(size=n)
    proxy, noise, signal = _panel(
        rng, z, w, int(params.get("n_proxy", 10)), int(params.get("n_noise", 34)),
        float(params.get("rho_P", 0.0)), float(params.get("rho_ZS", 0.0)),
        float(params.get("rho_W", 0.8))
    )
    eta0 = _eta(params, z, age_std, sex, w, latent_u)
    if alpha is None:
        alpha = solve_intercept(eta0, prevalence)
    p = expit(alpha + eta0)
    y = (rng.random(n) < p).astype(int) if generate_y else np.zeros(n, dtype=int)
    data = SimData(z.copy(), z, age_std, sex, proxy, noise, signal, w, y, p, float(alpha),
                   oracle_terms=np.column_stack([z, baseline_shape(z, str(params.get("baseline_shape", "second_Hermite")))]))
    return apply_panel_missingness(data, str(params.get("missingness", "none")), int(seed),
                                   float(params.get("missingness_target_rate", 0.0)),
                                   float(params.get("missingness_mar_slope", 0.0)))



def apply_panel_missingness(data: SimData, mechanism: str, seed: int,
                            target_rate: float = 0.20, mar_slope: float = 0.8) -> SimData:
    """Apply A-004 panel-only missingness after outcome generation.

    The returned object is a shallow numerical copy with NaNs introduced only in
    proxy, noise and signal channels. Baseline, age and sex remain observed.
    """
    mechanism = str(mechanism)
    if mechanism == "none" or float(target_rate) <= 0.0:
        return data
    rng = np.random.default_rng(child_seed64(int(seed), "panel_missingness"))
    if mechanism == "empirical_like_MCAR":
        p_row = np.full(data.z.size, float(target_rate), dtype=float)
    elif mechanism == "baseline_dependent_MAR":
        if abs(float(target_rate) - 0.20) > 1e-12 or abs(float(mar_slope) - 0.8) > 1e-12:
            raise ValueError("A-004 baseline-dependent MAR is frozen at marginal 0.20 and slope 0.8")
        p_row = expit(-1.5619223658217445 + 0.8 * data.z)
    else:
        raise ValueError(f"unknown missingness mechanism: {mechanism}")
    proxy = np.array(data.proxy, copy=True)
    noise = np.array(data.noise, copy=True)
    signal = np.array(data.signal, copy=True)
    if proxy.size:
        proxy[rng.random(proxy.shape) < p_row[:, None]] = np.nan
    if noise.size:
        noise[rng.random(noise.shape) < p_row[:, None]] = np.nan
    signal[rng.random(signal.shape) < p_row] = np.nan
    return SimData(
        baseline=np.array(data.baseline, copy=True), z=np.array(data.z, copy=True),
        age_std=np.array(data.age_std, copy=True), sex=np.array(data.sex, copy=True),
        proxy=proxy, noise=noise, signal=signal, w=np.array(data.w, copy=True),
        y=np.array(data.y, copy=True), p_true=np.array(data.p_true, copy=True), alpha=float(data.alpha),
        raw_egfr=None if data.raw_egfr is None else np.array(data.raw_egfr, copy=True),
        raw_age=None if data.raw_age is None else np.array(data.raw_age, copy=True),
        oracle_terms=None if data.oracle_terms is None else np.array(data.oracle_terms, copy=True),
    )


def population_alpha_mechanistic(params: Mapping[str, float], prevalence: float,
                                  nodes: int = 80, lower: float = -30.0, upper: float = 30.0,
                                  tol: float = 1e-12, max_iter: int = 300) -> float:
    """Solve the mechanistic population intercept by deterministic quadrature."""
    gh_x, gh_w = hermgauss(int(nodes))
    z = np.sqrt(2.0) * gh_x
    weights = gh_w / np.sqrt(np.pi)
    sigma_other = float(np.sqrt(float(params.get("theta_age", 0.0)) ** 2
                                + float(params.get("beta", 0.0)) ** 2
                                + float(params.get("tau_U", 0.0)) ** 2))
    q = np.sqrt(2.0) * gh_x
    base_z = (float(params["lambda"]) * z
              + float(params["gamma"]) * baseline_shape(z, str(params.get("baseline_shape", "second_Hermite"))))
    sex_p = float(params.get("sex_prevalence", 0.3482142857))
    sex_effect = float(params.get("theta_sex", 0.0))
    eta0 = base_z[:, None] + sigma_other * q[None, :]
    joint_w = weights[:, None] * weights[None, :]

    def mean_probability(alpha: float) -> float:
        p0 = np.sum(joint_w * expit(alpha + eta0))
        p1 = np.sum(joint_w * expit(alpha + eta0 + sex_effect))
        return float((1.0 - sex_p) * p0 + sex_p * p1)

    lo, hi = float(lower), float(upper)
    if mean_probability(lo) >= prevalence or mean_probability(hi) <= prevalence:
        raise ValueError("prevalence-calibration bracket does not contain target")
    for _ in range(int(max_iter)):
        mid = (lo + hi) / 2.0
        if mean_probability(mid) < float(prevalence):
            lo = mid
        else:
            hi = mid
        if abs(mean_probability((lo + hi) / 2.0) - float(prevalence)) <= float(tol):
            break
    return float((lo + hi) / 2.0)

def _inverse_quantile(u: np.ndarray, grid: list[dict]) -> np.ndarray:
    probs = np.asarray([row["probability"] for row in grid], dtype=float)
    vals = np.asarray([row["value"] for row in grid], dtype=float)
    return np.interp(u, probs, vals)



_ANCHOR_SHAPE_CACHE: dict[str, dict] = {}


def anchor_shape_spec(targets: Mapping) -> dict:
    key = str(targets.get("version", "unknown")) + "|" + str(targets["cohort"]["primary_events"])
    if key in _ANCHOR_SHAPE_CACHE:
        return _ANCHOR_SHAPE_CACHE[key]
    grid = targets["cohort"]["index_egfr"]["quantile_grid"]
    probs = np.asarray([r["probability"] for r in grid], dtype=float)
    vals = np.asarray([r["value"] for r in grid], dtype=float)
    u = np.linspace(1e-6, 1.0 - 1e-6, 250_000)
    egfr = np.interp(u, probs, vals)
    edges = np.asarray([5.0, 30.0, 45.0, 60.0, 75.0, 90.0, 120.0, 250.0])
    centers = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        x = egfr[(egfr >= lo) & (egfr < hi)]
        centers.append(float(np.median(x)))
    rates = np.asarray([r["prevalence"] for r in targets["cohort"]["egfr_bands"]], dtype=float)
    logits = logit(np.clip(rates, 1e-8, 1.0 - 1e-8))
    interpolator = PchipInterpolator(np.asarray(centers), logits, extrapolate=False)
    raw = interpolator(np.clip(egfr, centers[0], centers[-1]))
    edges = np.asarray([5.0, 30.0, 45.0, 60.0, 75.0, 90.0, 120.0, 250.0])
    band_idx = np.clip(np.digitize(egfr, edges) - 1, 0, 6)
    band_raw = logits[band_idx]
    egfr_mean = float(np.mean(egfr)); egfr_sd = float(np.std(egfr))
    x_linear = -(egfr - egfr_mean) / egfr_sd
    design = np.column_stack([np.ones_like(x_linear), x_linear])
    coef = np.linalg.lstsq(design, band_raw, rcond=None)[0]
    residual = band_raw - design @ coef
    spec = {
        "centers": np.asarray(centers), "logits": logits,
        "mean": float(np.mean(raw)), "sd": float(np.std(raw)),
        "band_mean": float(np.mean(band_raw)), "band_sd": float(np.std(band_raw)),
        "egfr_mean": egfr_mean, "egfr_sd": egfr_sd,
        "linear_intercept": float(coef[0]), "linear_slope": float(coef[1]),
        "residual_mean": float(np.mean(residual)), "residual_sd": float(np.std(residual)),
        "interpolator": interpolator,
    }
    _ANCHOR_SHAPE_CACHE[key] = spec
    return spec


def anchor_terms(raw_egfr: np.ndarray, targets: Mapping) -> np.ndarray:
    """Orthogonal empirical linear and nonlinear baseline terms for anchor calibration."""
    spec = anchor_shape_spec(targets)
    edges = np.asarray([5.0, 30.0, 45.0, 60.0, 75.0, 90.0, 120.0, 250.0])
    idx = np.clip(np.digitize(raw_egfr, edges) - 1, 0, 6)
    band_raw = spec["logits"][idx]
    x = -(raw_egfr - spec["egfr_mean"]) / spec["egfr_sd"]
    residual = band_raw - (spec["linear_intercept"] + spec["linear_slope"] * x)
    r = (residual - spec["residual_mean"]) / spec["residual_sd"]
    return np.column_stack([x, r])


def anchor_shape(raw_egfr: np.ndarray, targets: Mapping) -> np.ndarray:
    return anchor_terms(raw_egfr, targets)[:, 1]


def generate_anchor(n: int, seed: int, params: Mapping[str, float], targets: Mapping,
                    alpha: Optional[float] = None, generate_y: bool = True) -> SimData:
    """Generate the aggregate-parametric empirical anchor.

    Protocol v1.1.0/A-002: raw eGFR is sampled from the frozen inverse CDF.
    Fitted empirical arms receive raw eGFR; the generating equation and anchor
    oracle receive the exact accepted orthogonal linear and seven-band nonlinear
    x/r basis defined by :func:`anchor_terms`.
    """
    rng = np.random.default_rng(seed)
    eps = 1e-10
    u_egfr = np.clip(rng.random(n), eps, 1.0 - eps)
    raw_egfr = _inverse_quantile(u_egfr, targets["cohort"]["index_egfr"]["quantile_grid"])
    z = -norm.ppf(u_egfr)
    u_age = np.clip(rng.random(n), eps, 1.0 - eps)
    raw_age = _inverse_quantile(u_age, targets["cohort"]["age"]["quantile_grid"])
    age_mean = float(targets["cohort"]["age"]["mean"])
    age_sd = float(targets["cohort"]["age"]["sd"])
    age_std = (raw_age - age_mean) / age_sd
    sex_prob = float(targets["cohort"]["women"]["pct"]) / 100.0
    sex = rng.binomial(1, sex_prob, size=n).astype(float)
    w = rng.normal(size=n)
    latent_u = rng.normal(size=n)
    proxy, noise, signal = _panel(
        rng, z, w, int(params.get("n_proxy", 10)), int(params.get("n_noise", 34)),
        float(params.get("rho_P", 0.0)), float(params.get("rho_ZS", 0.0)),
        float(params.get("rho_W", 0.8))
    )
    if "lambda_anchor" in params or "gamma_anchor" in params:
        terms = anchor_terms(raw_egfr, targets)
        eta0 = (float(params.get("lambda_anchor", 0.0)) * terms[:, 0]
                + float(params.get("gamma_anchor", 0.0)) * terms[:, 1]
                + float(params.get("theta_age", 0.0)) * age_std
                + float(params.get("theta_sex", 0.0)) * sex
                + float(params.get("beta", 0.0)) * w
                + float(params.get("tau_U", 0.0)) * latent_u)
        oracle_terms = terms
    elif "kappa_anchor" in params:
        g = anchor_shape(raw_egfr, targets)
        eta0 = (float(params["kappa_anchor"]) * g
                + float(params.get("theta_age", 0.0)) * age_std
                + float(params.get("theta_sex", 0.0)) * sex
                + float(params.get("beta", 0.0)) * w
                + float(params.get("tau_U", 0.0)) * latent_u)
        oracle_terms = g.reshape(-1, 1)
    else:
        eta0 = _eta(params, z, age_std, sex, w, latent_u)
        oracle_terms = np.column_stack([z, h2(z)])
    prevalence = float(targets["cohort"]["prevalence"])
    if alpha is None:
        alpha = solve_intercept(eta0, prevalence)
    p = expit(alpha + eta0)
    y = (rng.random(n) < p).astype(int) if generate_y else np.zeros(n, dtype=int)
    data = SimData(raw_egfr, z, age_std, sex, proxy, noise, signal, w, y, p,
                   float(alpha), raw_egfr=raw_egfr, raw_age=raw_age, oracle_terms=oracle_terms)
    return apply_panel_missingness(data, str(params.get("missingness", "none")), int(seed),
                                   float(params.get("missingness_target_rate", 0.0)),
                                   float(params.get("missingness_mar_slope", 0.0)))


def estimate_population_alpha(generator, params: Mapping[str, float], prevalence: float,
                              seed: int, n: int = 120_000, targets: Optional[Mapping] = None) -> float:
    data = generator(n=n, seed=seed, params=params, prevalence=prevalence,
                     alpha=0.0, generate_y=False) if targets is None else generator(
                         n=n, seed=seed, params=params, targets=targets,
                         alpha=0.0, generate_y=False)
    # p_true was generated under alpha=0; reconstruct eta via logit safely.
    p = np.clip(data.p_true, 1e-14, 1.0 - 1e-14)
    eta0 = np.log(p / (1.0 - p))
    return solve_intercept(eta0, prevalence)
