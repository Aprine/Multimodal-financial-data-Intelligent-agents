from __future__ import annotations

import numpy as np
import pandas as pd


def compute_sma_daily_volatility(
    returns: pd.Series | np.ndarray,
    window: int = 90,
    shift_for_no_lookahead: bool = True,
) -> pd.Series:
    series = pd.Series(returns, dtype=float)
    if window < 2:
        raise ValueError("window must be at least 2")
    daily_vol = series.rolling(window=window, min_periods=window).std(ddof=1)
    if shift_for_no_lookahead:
        daily_vol = daily_vol.shift(1)
    daily_vol.name = "SMA_DailyVol"
    return daily_vol


def compute_sma_annualized_volatility(
    returns: pd.Series | np.ndarray,
    window: int = 90,
    annualization_factor: int = 252,
    shift_for_no_lookahead: bool = True,
) -> pd.Series:
    daily_vol = compute_sma_daily_volatility(
        returns=returns,
        window=window,
        shift_for_no_lookahead=shift_for_no_lookahead,
    )
    annualized = daily_vol * np.sqrt(annualization_factor)
    annualized.name = "SMA_AnnualVol"
    return annualized
