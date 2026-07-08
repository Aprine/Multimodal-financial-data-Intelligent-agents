from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.utils import assert_finite_array, ensure_parent_directory


def clean_stock_history(raw: pd.DataFrame, config: dict, logger: logging.Logger | None = None) -> pd.DataFrame:
    date_column = config["preprocessing"]["date_column"]
    price_column = config["preprocessing"]["price_column"]
    preferred_columns = [column for column in config["preprocessing"]["preferred_columns"] if column in raw.columns]
    min_trading_days = int(config["preprocessing"]["min_trading_days"])

    frame = raw.copy()
    frame = frame.sort_values(date_column).drop_duplicates(subset=[date_column], keep="last")
    frame = frame[preferred_columns].copy()

    numeric_columns = [column for column in frame.columns if column != date_column]
    for column in numeric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    missing_before = frame.isna().sum()
    frame = frame.dropna(subset=[date_column, price_column])
    frame = frame[frame[price_column] > 0].copy()

    if len(frame) < min_trading_days:
        raise ValueError(f"Stock history has only {len(frame)} valid rows; required at least {min_trading_days}")

    frame["LogReturn"] = np.log(frame[price_column] / frame[price_column].shift(1))
    frame = frame.dropna(subset=["LogReturn"]).copy()
    assert_finite_array(frame["LogReturn"].to_numpy(), "LogReturn")

    mean_return = float(frame["LogReturn"].mean())
    frame["DemeanedLogReturn"] = frame["LogReturn"] - mean_return
    assert_finite_array(frame["DemeanedLogReturn"].to_numpy(), "DemeanedLogReturn")

    frame["TradingDayIndex"] = np.arange(len(frame), dtype=int)
    output_path = ensure_parent_directory(config["preprocessing"]["clean_stock_output"])
    frame.to_csv(output_path, index=False)

    if logger:
        logger.info("Stock rows before cleaning: %d", len(raw))
        logger.info("Missing values before required-row drop: %s", missing_before.to_dict())
        logger.info("Clean stock rows after return construction: %d", len(frame))
        logger.info("Mean daily log return removed: %.10f", mean_return)
        logger.info("Saved clean stock data to %s", output_path)

    return frame


def validate_no_lookahead_window(frame: pd.DataFrame, signal_column: str, window: int) -> None:
    first_valid = frame[signal_column].first_valid_index()
    if first_valid is None:
        raise ValueError(f"{signal_column} has no valid values")
    position = frame.index.get_loc(first_valid)
    if position < window - 1:
        raise ValueError(
            f"{signal_column} appears before enough observations are available: "
            f"first valid position {position}, required at least {window - 1}"
        )
