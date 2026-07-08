from __future__ import annotations

from math import log, sqrt

from src.pricing.common import discount_factor, intrinsic_value, normal_cdf, normalize_option_type, safe_time_to_maturity, validate_pricing_inputs


def black_scholes_merton_price(
    spot: float,
    strike: float,
    time_to_maturity: float,
    rate: float,
    sigma_annual: float,
    option_type: str,
    dividend_yield: float = 0.0,
) -> float:
    validate_pricing_inputs(spot, strike, time_to_maturity, sigma_annual)
    normalized = normalize_option_type(option_type)
    time_to_maturity = safe_time_to_maturity(time_to_maturity)

    if time_to_maturity == 0.0:
        return intrinsic_value(spot, strike, normalized)
    if sigma_annual == 0.0:
        forward = spot * float((2.718281828459045) ** ((rate - dividend_yield) * time_to_maturity))
        discounted = discount_factor(rate, time_to_maturity)
        if normalized == "call":
            return discounted * max(forward - strike, 0.0)
        return discounted * max(strike - forward, 0.0)

    sqrt_t = sqrt(time_to_maturity)
    d1 = (log(spot / strike) + (rate - dividend_yield + 0.5 * sigma_annual**2) * time_to_maturity) / (
        sigma_annual * sqrt_t
    )
    d2 = d1 - sigma_annual * sqrt_t
    discounted_spot = spot * float((2.718281828459045) ** (-dividend_yield * time_to_maturity))
    discounted_strike = strike * discount_factor(rate, time_to_maturity)

    if normalized == "call":
        return discounted_spot * normal_cdf(d1) - discounted_strike * normal_cdf(d2)
    return discounted_strike * normal_cdf(-d2) - discounted_spot * normal_cdf(-d1)


def put_call_parity_gap(
    call_price: float,
    put_price: float,
    spot: float,
    strike: float,
    time_to_maturity: float,
    rate: float,
    dividend_yield: float = 0.0,
) -> float:
    discounted_spot = spot * float((2.718281828459045) ** (-dividend_yield * time_to_maturity))
    discounted_strike = strike * float((2.718281828459045) ** (-rate * time_to_maturity))
    return float(call_price - put_price - (discounted_spot - discounted_strike))
