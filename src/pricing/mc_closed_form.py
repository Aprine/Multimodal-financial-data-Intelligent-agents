from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.pricing.common import build_rng, discount_factor, option_payoff, safe_time_to_maturity, validate_pricing_inputs


@dataclass(frozen=True)
class MonteCarloResult:
    price: float
    standard_error: float
    paths: int
    terminal_mean: float
    terminal_std: float


def monte_carlo_gbm_price(
    spot: float,
    strike: float,
    time_to_maturity: float,
    rate: float,
    sigma_annual: float,
    option_type: str,
    paths: int = 100_000,
    seed: int | None = None,
    antithetic_variates: bool = True,
) -> MonteCarloResult:
    validate_pricing_inputs(spot, strike, time_to_maturity, sigma_annual)
    time_to_maturity = safe_time_to_maturity(time_to_maturity)
    if paths < 1:
        raise ValueError("paths must be positive")

    rng = build_rng(seed)
    if time_to_maturity == 0.0:
        payoff = option_payoff(np.array([spot]), strike, option_type)
        price = float(payoff[0])
        return MonteCarloResult(price=price, standard_error=0.0, paths=1, terminal_mean=float(spot), terminal_std=0.0)

    drift = (rate - 0.5 * sigma_annual**2) * time_to_maturity
    diffusion = sigma_annual * np.sqrt(time_to_maturity)

    if antithetic_variates:
        half_paths = paths // 2
        normal_draws = rng.standard_normal(half_paths)
        if paths % 2 == 0:
            z = np.concatenate([normal_draws, -normal_draws])
        else:
            extra = rng.standard_normal(1)
            z = np.concatenate([normal_draws, -normal_draws, extra])
    else:
        z = rng.standard_normal(paths)

    terminal_prices = spot * np.exp(drift + diffusion * z)
    payoffs = option_payoff(terminal_prices, strike, option_type)
    discounted_payoffs = discount_factor(rate, time_to_maturity) * payoffs
    price = float(np.mean(discounted_payoffs))
    standard_error = float(np.std(discounted_payoffs, ddof=1) / np.sqrt(len(discounted_payoffs))) if len(discounted_payoffs) > 1 else 0.0
    return MonteCarloResult(
        price=price,
        standard_error=standard_error,
        paths=int(len(discounted_payoffs)),
        terminal_mean=float(np.mean(terminal_prices)),
        terminal_std=float(np.std(terminal_prices, ddof=1)) if len(terminal_prices) > 1 else 0.0,
    )
