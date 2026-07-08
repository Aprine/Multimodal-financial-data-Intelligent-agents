from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.pricing.common import build_rng, discount_factor, option_payoff, safe_time_to_maturity, validate_pricing_inputs


@dataclass(frozen=True)
class MilsteinResult:
    price: float
    standard_error: float
    paths: int
    steps: int
    step_size: float


def milstein_gbm_price(
    spot: float,
    strike: float,
    time_to_maturity: float,
    rate: float,
    sigma_annual: float,
    option_type: str,
    paths: int = 100_000,
    step_size: float = 0.01,
    seed: int | None = None,
    antithetic_variates: bool = True,
) -> MilsteinResult:
    validate_pricing_inputs(spot, strike, time_to_maturity, sigma_annual)
    time_to_maturity = safe_time_to_maturity(time_to_maturity)
    if paths < 1:
        raise ValueError("paths must be positive")
    if step_size <= 0:
        raise ValueError("step_size must be positive")

    if time_to_maturity == 0.0:
        payoff = option_payoff(np.array([spot]), strike, option_type)
        price = float(payoff[0])
        return MilsteinResult(price=price, standard_error=0.0, paths=1, steps=0, step_size=step_size)

    rng = build_rng(seed)
    steps = max(1, int(np.ceil(time_to_maturity / step_size)))
    dt = time_to_maturity / steps
    sqrt_dt = np.sqrt(dt)

    if antithetic_variates:
        half_paths = paths // 2
        normals = rng.standard_normal((half_paths, steps))
        if paths % 2 == 0:
            z = np.vstack([normals, -normals])
        else:
            extra = rng.standard_normal((1, steps))
            z = np.vstack([normals, -normals, extra])
    else:
        z = rng.standard_normal((paths, steps))

    prices = np.full(z.shape[0], spot, dtype=float)
    sigma_sq = sigma_annual**2
    for step in range(steps):
        d_w = sqrt_dt * z[:, step]
        prices = prices + rate * prices * dt + sigma_annual * prices * d_w + 0.5 * sigma_sq * prices * (d_w**2 - dt)
        prices = np.maximum(prices, 1e-12)

    payoffs = option_payoff(prices, strike, option_type)
    discounted_payoffs = discount_factor(rate, time_to_maturity) * payoffs
    price = float(np.mean(discounted_payoffs))
    standard_error = float(np.std(discounted_payoffs, ddof=1) / np.sqrt(len(discounted_payoffs))) if len(discounted_payoffs) > 1 else 0.0
    return MilsteinResult(price=price, standard_error=standard_error, paths=int(len(discounted_payoffs)), steps=steps, step_size=float(dt))
