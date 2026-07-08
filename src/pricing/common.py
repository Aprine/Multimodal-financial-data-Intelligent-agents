from __future__ import annotations

from dataclasses import dataclass
from math import erf, exp, sqrt
from typing import Literal

import numpy as np

OptionType = Literal["call", "put"]


def normalize_option_type(option_type: str) -> OptionType:
    normalized = option_type.strip().lower()
    if normalized in {"call", "c"}:
        return "call"
    if normalized in {"put", "p"}:
        return "put"
    raise ValueError(f"Unsupported option type: {option_type}")


def option_payoff(terminal_prices: np.ndarray, strike: float, option_type: str) -> np.ndarray:
    normalized = normalize_option_type(option_type)
    prices = np.asarray(terminal_prices, dtype=float)
    if normalized == "call":
        return np.maximum(prices - strike, 0.0)
    return np.maximum(strike - prices, 0.0)


def intrinsic_value(spot: float, strike: float, option_type: str) -> float:
    normalized = normalize_option_type(option_type)
    if normalized == "call":
        return max(float(spot) - strike, 0.0)
    return max(strike - float(spot), 0.0)


def discount_factor(rate: float, time_to_maturity: float) -> float:
    return float(exp(-rate * time_to_maturity))


def normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + erf(value / sqrt(2.0)))


def safe_time_to_maturity(time_to_maturity: float) -> float:
    if time_to_maturity < 0:
        raise ValueError("time_to_maturity cannot be negative")
    return float(time_to_maturity)


def build_rng(seed: int | None = None) -> np.random.Generator:
    return np.random.default_rng(seed)


def validate_pricing_inputs(spot: float, strike: float, time_to_maturity: float, sigma_annual: float) -> None:
    if spot <= 0:
        raise ValueError("spot must be positive")
    if strike <= 0:
        raise ValueError("strike must be positive")
    if time_to_maturity < 0:
        raise ValueError("time_to_maturity must be non-negative")
    if sigma_annual < 0:
        raise ValueError("sigma_annual must be non-negative")
