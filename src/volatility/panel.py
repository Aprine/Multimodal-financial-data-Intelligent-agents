from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils import ensure_parent_directory
from src.volatility.ema import compute_ema_annualized_volatility, compute_ema_daily_volatility
from src.volatility.garch import compute_garch_daily_volatility
from src.volatility.sma import compute_sma_annualized_volatility, compute_sma_daily_volatility


def build_volatility_panel(
    clean_data: pd.DataFrame,
    config: dict,
    test_positions: list[int] | None = None,
    logger: logging.Logger | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    date_column = config["preprocessing"]["date_column"]
    price_column = config["preprocessing"]["price_column"]
    return_column = "DemeanedLogReturn"
    annualization_factor = int(config["volatility"]["annualization_factor"])
    sma_window = int(config["volatility"]["sma_window"])
    garch_window = int(config["volatility"].get("garch_window", sma_window))
    ema_lambda = float(config["volatility"]["ema_lambda"])

    panel = clean_data[[date_column, price_column, "LogReturn", return_column]].copy()
    panel["SMA_DailyVol"] = compute_sma_daily_volatility(panel[return_column], window=sma_window)
    panel["SMA_AnnualVol"] = panel["SMA_DailyVol"] * np.sqrt(annualization_factor)
    panel["EMA_DailyVol"] = compute_ema_daily_volatility(panel[return_column], lambda_=ema_lambda, seed_window=sma_window)
    panel["EMA_AnnualVol"] = panel["EMA_DailyVol"] * np.sqrt(annualization_factor)
    panel["GARCH_DailyVol"] = np.nan
    panel["GARCH_AnnualVol"] = np.nan

    resolved_positions = sorted(set(test_positions or []))
    if resolved_positions:
        for position in resolved_positions:
            if position < garch_window:
                raise ValueError(f"Test position {position} does not have enough history for a {garch_window}-day window")
            window_returns = panel[return_column].iloc[position - garch_window : position]
            garch_daily, fit_result = compute_garch_daily_volatility(window_returns, logger=logger)
            panel.loc[panel.index[position], "GARCH_DailyVol"] = garch_daily
            panel.loc[panel.index[position], "GARCH_AnnualVol"] = garch_daily * np.sqrt(annualization_factor)
            if logger:
                logger.info(
                    "GARCH fit at position %d using %d returns: method=%s converged=%s ll=%.6f",
                    position,
                    len(window_returns),
                    fit_result.method,
                    fit_result.converged,
                    fit_result.log_likelihood,
                )

    output_path = ensure_parent_directory(config["volatility"]["full_volatility_output"])
    panel.to_csv(output_path, index=False)

    if logger:
        logger.info("Saved volatility panel to %s", output_path)

    test_table = panel.iloc[resolved_positions].copy() if resolved_positions else pd.DataFrame(columns=panel.columns)
    return panel, test_table


def build_spot_volatility_table(
    clean_data: pd.DataFrame,
    test_positions: list[int],
    config: dict,
    logger: logging.Logger | None = None,
) -> pd.DataFrame:
    panel, test_table = build_volatility_panel(clean_data, config, test_positions=test_positions, logger=logger)
    columns = [
        config["preprocessing"]["date_column"],
        config["preprocessing"]["price_column"],
        "LogReturn",
        "DemeanedLogReturn",
        "SMA_DailyVol",
        "SMA_AnnualVol",
        "EMA_DailyVol",
        "EMA_AnnualVol",
        "GARCH_DailyVol",
        "GARCH_AnnualVol",
    ]
    test_table = panel.iloc[test_positions][columns].copy()
    output_path = ensure_parent_directory(config["volatility"]["spot_volatility_table"])
    test_table.to_csv(output_path, index=False)
    if logger:
        logger.info("Saved 10-day spot volatility table to %s", output_path)
    return test_table
