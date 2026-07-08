from __future__ import annotations

import logging
from dataclasses import dataclass
from math import exp
from typing import Callable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class GarchFitResult:
    omega: float
    alpha: float
    beta: float
    unconditional_variance: float
    last_conditional_variance: float
    next_conditional_variance: float
    log_likelihood: float
    converged: bool
    iterations: int
    method: str


def fit_garch11_mle(returns: pd.Series | np.ndarray, logger: logging.Logger | None = None) -> GarchFitResult:
    values = np.asarray(pd.Series(returns, dtype=float).dropna(), dtype=float)
    if values.ndim != 1:
        raise ValueError("returns must be one-dimensional")
    if len(values) < 20:
        raise ValueError("GARCH(1,1) requires at least 20 observations")

    try:
        return _fit_garch_with_arch(values, logger)
    except Exception as arch_error:
        if logger:
            logger.info("arch package unavailable or failed; falling back to SciPy MLE: %s", arch_error)
        return _fit_garch_with_scipy(values, logger)


def forecast_next_day_sigma(returns: pd.Series | np.ndarray, fit_result: GarchFitResult) -> float:
    values = np.asarray(pd.Series(returns, dtype=float).dropna(), dtype=float)
    conditional_variances = _conditional_variance_path(values, fit_result.omega, fit_result.alpha, fit_result.beta)
    next_variance = fit_result.omega + fit_result.alpha * values[-1] ** 2 + fit_result.beta * conditional_variances[-1]
    return float(np.sqrt(max(next_variance, 1e-12)))


def compute_garch_daily_volatility(
    returns: pd.Series | np.ndarray,
    logger: logging.Logger | None = None,
) -> tuple[float, GarchFitResult]:
    fit_result = fit_garch11_mle(returns, logger=logger)
    sigma = forecast_next_day_sigma(returns, fit_result)
    return sigma, fit_result


def _fit_garch_with_arch(values: np.ndarray, logger: logging.Logger | None) -> GarchFitResult:
    from arch import arch_model  # type: ignore

    scaled = values * 100.0
    model = arch_model(scaled, mean="Zero", vol="GARCH", p=1, q=1, dist="normal", rescale=False)
    fit = model.fit(disp="off", update_freq=0)
    params = fit.params
    omega = float(params["omega"]) / 10000.0
    alpha = float(params["alpha[1]"])
    beta = float(params["beta[1]"])
    conditional_volatility = np.asarray(fit.conditional_volatility, dtype=float) / 100.0
    last_conditional_variance = float(conditional_volatility[-1] ** 2)
    next_variance = omega + alpha * values[-1] ** 2 + beta * last_conditional_variance
    unconditional_variance = omega / max(1.0 - alpha - beta, 1e-12)
    converged = int(getattr(fit, "convergence_flag", 0)) == 0
    if logger and not converged:
        logger.warning("arch GARCH(1,1) fit did not converge cleanly; convergence_flag=%s", getattr(fit, "convergence_flag", None))
    return GarchFitResult(
        omega=omega,
        alpha=alpha,
        beta=beta,
        unconditional_variance=float(unconditional_variance),
        last_conditional_variance=last_conditional_variance,
        next_conditional_variance=float(next_variance),
        log_likelihood=float(getattr(fit, "loglikelihood", np.nan)),
        converged=converged,
        iterations=int(getattr(fit, "iterations", 0)),
        method="arch",
    )


def _fit_garch_with_scipy(values: np.ndarray, logger: logging.Logger | None) -> GarchFitResult:
    try:
        from scipy.optimize import minimize  # type: ignore
    except Exception as exc:
        raise ImportError("SciPy is required for the fallback GARCH(1,1) implementation") from exc

    variance = float(np.var(values, ddof=1))
    variance = max(variance, 1e-12)
    alpha0 = 0.05
    beta0 = 0.90
    omega0 = max(variance * (1.0 - alpha0 - beta0), 1e-8)
    theta0 = _params_to_theta(omega0, alpha0, beta0)

    objective = lambda theta: _negative_log_likelihood(theta, values)
    result = minimize(objective, theta0, method="L-BFGS-B")
    omega, alpha, beta = _theta_to_params(result.x)
    conditional_variances = _conditional_variance_path(values, omega, alpha, beta)
    next_variance = omega + alpha * values[-1] ** 2 + beta * conditional_variances[-1]
    unconditional_variance = omega / max(1.0 - alpha - beta, 1e-12)
    if logger and not result.success:
        logger.warning("SciPy GARCH(1,1) fit did not converge cleanly: %s", result.message)
    return GarchFitResult(
        omega=float(omega),
        alpha=float(alpha),
        beta=float(beta),
        unconditional_variance=float(unconditional_variance),
        last_conditional_variance=float(conditional_variances[-1]),
        next_conditional_variance=float(next_variance),
        log_likelihood=float(-result.fun),
        converged=bool(result.success),
        iterations=int(result.nit),
        method="scipy-mle",
    )


def _negative_log_likelihood(theta: np.ndarray, values: np.ndarray) -> float:
    omega, alpha, beta = _theta_to_params(theta)
    if not np.isfinite(omega) or not np.isfinite(alpha) or not np.isfinite(beta):
        return 1e12
    conditional_variances = _conditional_variance_path(values, omega, alpha, beta)
    if np.any(~np.isfinite(conditional_variances)) or np.any(conditional_variances <= 0):
        return 1e12
    log_likelihood = -0.5 * np.sum(np.log(2.0 * np.pi) + np.log(conditional_variances) + values**2 / conditional_variances)
    if not np.isfinite(log_likelihood):
        return 1e12
    return float(-log_likelihood)


def _conditional_variance_path(values: np.ndarray, omega: float, alpha: float, beta: float) -> np.ndarray:
    conditional_variances = np.empty_like(values, dtype=float)
    initial_variance = max(float(np.var(values, ddof=1)), 1e-12)
    conditional_variances[0] = initial_variance
    for position in range(1, len(values)):
        next_variance = omega + alpha * values[position - 1] ** 2 + beta * conditional_variances[position - 1]
        conditional_variances[position] = max(float(next_variance), 1e-12)
    return conditional_variances


def _theta_to_params(theta: np.ndarray) -> tuple[float, float, float]:
    omega = float(np.exp(theta[0]))
    alpha = float(_sigmoid(theta[1]))
    beta_cap = max(1.0 - alpha - 1e-8, 1e-8)
    beta = float(beta_cap * _sigmoid(theta[2]))
    return omega, alpha, beta


def _params_to_theta(omega: float, alpha: float, beta: float) -> np.ndarray:
    alpha = min(max(alpha, 1e-8), 1.0 - 1e-8)
    beta_cap = max(1.0 - alpha - 1e-8, 1e-8)
    beta_ratio = min(max(beta / beta_cap, 1e-8), 1.0 - 1e-8)
    return np.array([
        np.log(max(omega, 1e-12)),
        _logit(alpha),
        _logit(beta_ratio),
    ])


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = exp(-value)
        return 1.0 / (1.0 + z)
    z = exp(value)
    return z / (1.0 + z)


def _logit(value: float) -> float:
    value = min(max(value, 1e-12), 1.0 - 1e-12)
    return float(np.log(value / (1.0 - value)))
