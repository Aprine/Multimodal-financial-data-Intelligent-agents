from __future__ import annotations

import glob
import logging
from pathlib import Path

import pandas as pd

from src.utils import require_columns, resolve_project_path


def load_stock_history(config: dict, logger: logging.Logger | None = None) -> pd.DataFrame:
    stock_path = _select_stock_history_path(config)
    if logger:
        logger.info("Loading stock history from %s", stock_path)

    frame = pd.read_csv(stock_path)
    required_columns = config["preprocessing"]["required_columns"]
    require_columns(frame.columns, required_columns, context=str(stock_path))

    date_column = config["preprocessing"]["date_column"]
    frame[date_column] = pd.to_datetime(frame[date_column], errors="coerce")
    if frame[date_column].isna().any():
        bad_rows = int(frame[date_column].isna().sum())
        raise ValueError(f"Stock history has {bad_rows} rows with invalid dates")

    return frame


def load_option_price_files(config: dict, logger: logging.Logger | None = None) -> pd.DataFrame | None:
    pattern = resolve_project_path(config["options"]["options_price_csv_pattern"])
    paths = sorted(glob.glob(str(pattern)))
    if not paths:
        if logger:
            logger.warning("No option market CSV files found under pattern: %s", pattern)
        return None

    frames = []
    for path in paths:
        frame = pd.read_csv(path)
        frame["SourceFile"] = Path(path).name
        frames.append(frame)
    options = pd.concat(frames, ignore_index=True)
    if logger:
        logger.info("Loaded %d option rows from %d files", len(options), len(paths))
    return options


def load_risk_free_rate(config: dict, logger: logging.Logger | None = None) -> float:
    rate_data = load_risk_free_rate_data(config, logger=logger)
    if isinstance(rate_data, pd.DataFrame):
        latest_rate = float(rate_data["Rate"].iloc[-1])
        if logger:
            logger.info("Using latest risk-free rate from CSV: %.6f", latest_rate)
        return latest_rate
    return float(rate_data)


def load_risk_free_rate_data(config: dict, logger: logging.Logger | None = None) -> float | pd.DataFrame:
    rate_config = config["risk_free_rate"]
    source = rate_config.get("source", "fixed")
    rates_path = resolve_project_path(config["paths"]["rates_csv"])

    if source == "csv" and rates_path.exists():
        rates = pd.read_csv(rates_path)
        date_column = rate_config["csv_date_column"]
        rate_column = rate_config["csv_rate_column"]
        require_columns(rates.columns, [date_column, rate_column], context=str(rates_path))
        rates[date_column] = pd.to_datetime(rates[date_column], errors="coerce")
        rates[rate_column] = pd.to_numeric(rates[rate_column], errors="coerce")
        rates = rates.dropna(subset=[date_column, rate_column]).sort_values(date_column)
        if rates.empty:
            raise ValueError(f"Risk-free rate CSV has no valid rows: {rates_path}")
        if rate_config.get("rate_is_percent", True):
            rates[rate_column] = rates[rate_column] / 100.0
        standardized = rates[[date_column, rate_column]].rename(columns={date_column: "Date", rate_column: "Rate"}).reset_index(drop=True)
        latest_rate = float(standardized["Rate"].iloc[-1])
        if rate_config.get("rate_is_percent", True):
            rate_units = "percent"
        else:
            rate_units = "decimal"
        if logger:
            logger.info(
                "Loaded %d risk-free rate rows from %s (%s input); latest rate %.6f",
                len(standardized),
                rates_path,
                rate_units,
                latest_rate,
            )
        return standardized

    fixed_rate = float(rate_config["fixed_annual_rate"])
    if logger:
        if source == "csv":
            logger.warning("Rate CSV was requested but not found at %s; using fixed rate %.6f", rates_path, fixed_rate)
        else:
            logger.info("Using fixed annual risk-free rate: %.6f", fixed_rate)
    return fixed_rate


def _select_stock_history_path(config: dict) -> Path:
    primary = resolve_project_path(config["paths"]["stock_history_csv"])
    stooq = resolve_project_path(config["paths"]["stock_history_stooq_csv"])
    if primary.exists():
        return primary
    if stooq.exists():
        return stooq
    raise FileNotFoundError(
        "No local stock history file found. Expected one of: "
        f"{primary} or {stooq}. Please provide a CSV with at least Date and Close columns."
    )
