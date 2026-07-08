from __future__ import annotations

import numpy as np
import pandas as pd


def compute_ema_daily_volatility(
    returns: pd.Series | np.ndarray,
    lambda_: float = 0.94,
    seed_window: int = 90,
) -> pd.Series:
    series = pd.Series(returns, dtype=float)
    if not 0.0 < lambda_ < 1.0:
        raise ValueError("lambda_ must lie in (0, 1)")
    if seed_window < 2:
        raise ValueError("seed_window must be at least 2")
    if len(series) < seed_window:
        raise ValueError(f"Need at least {seed_window} observations for EMA volatility")

    daily_vol = pd.Series(np.nan, index=series.index, dtype=float, name="EMA_DailyVol")

    weights = np.array([lambda_**power for power in range(seed_window - 1, -1, -1)], dtype=float)
    weights = weights / weights.sum()

    for position in range(seed_window, len(series)):
        window_returns = series.iloc[position - seed_window : position].to_numpy(dtype=float)
        variance = float(np.sum(weights * window_returns**2))
        daily_vol.iloc[position] = np.sqrt(max(variance, 1e-12))

    return daily_vol


def compute_ema_annualized_volatility(
    returns: pd.Series | np.ndarray,
    lambda_: float = 0.94,
    seed_window: int = 90,
    annualization_factor: int = 252,
) -> pd.Series:
    daily_vol = compute_ema_daily_volatility(returns=returns, lambda_=lambda_, seed_window=seed_window)
    annualized = daily_vol * np.sqrt(annualization_factor)
    annualized.name = "EMA_AnnualVol"
    return annualized
