from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.data_loader import load_option_price_files
from src.pricing.bsm import black_scholes_merton_price
from src.utils import ensure_parent_directory, require_columns


@dataclass(frozen=True)
class OptionSelection:
    option_type: str
    expiration: pd.Timestamp
    strikes: list[float]
    source: str


def build_option_market_data(
    clean_data: pd.DataFrame,
    config: dict,
    risk_free_rate: float,
    logger: logging.Logger | None = None,
) -> tuple[pd.DataFrame, dict[str, OptionSelection], list[int]]:
    market_options = load_option_price_files(config, logger=logger)
    test_days = int(config["options"]["test_days"])
    target_maturity = int(config["options"]["target_maturity_trading_days"])
    test_positions = list(range(len(clean_data) - test_days, len(clean_data)))

    if market_options is not None and not market_options.empty:
        options = _standardize_market_option_data(market_options, config)
        selected, filtered = _select_market_options(options, clean_data, test_positions, config, logger=logger)
        _save_selected_strikes(selected, config)
        return filtered, selected, test_positions

    fallback_mode = config["options"].get("fallback_mode", "")
    if fallback_mode != "synthetic_for_pipeline_validation":
        raise FileNotFoundError(
            "No option market data found. Provide CSV files under data/raw/AAPL/options/ "
            "or set options.fallback_mode to synthetic_for_pipeline_validation."
        )

    if logger:
        logger.warning(
            "No real option market data found. Generating synthetic option prices for pipeline validation only; "
            "do not interpret RMSE as real market fit."
        )
    options, selected = _generate_synthetic_option_data(clean_data, test_positions, target_maturity, config, risk_free_rate)
    _save_selected_strikes(selected, config)
    return options, selected, test_positions


def _standardize_market_option_data(raw: pd.DataFrame, config: dict) -> pd.DataFrame:
    require_columns(raw.columns, ["Date", "Expiration", "OptionType", "Strike"], context="option market data")
    price_column = _select_option_price_column(raw, config["options"]["accepted_price_columns"])

    frame = raw.copy()
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
    frame["Expiration"] = pd.to_datetime(frame["Expiration"], errors="coerce")
    frame["OptionType"] = frame["OptionType"].astype(str).str.strip().str.lower().replace({"c": "call", "p": "put"})
    frame["Strike"] = pd.to_numeric(frame["Strike"], errors="coerce")
    frame["MarketPrice"] = pd.to_numeric(frame[price_column], errors="coerce")
    frame["MarketPriceSource"] = price_column
    frame = frame.dropna(subset=["Date", "Expiration", "OptionType", "Strike", "MarketPrice"])
    frame = frame[frame["OptionType"].isin(["call", "put"])]
    frame = frame[frame["MarketPrice"] >= 0].copy()
    if frame.empty:
        raise ValueError("Option market data is empty after standardization")
    return frame[["Date", "Expiration", "OptionType", "Strike", "MarketPrice", "MarketPriceSource"]].copy()


def _select_option_price_column(raw: pd.DataFrame, accepted_columns: list[str]) -> str:
    for column in accepted_columns:
        if column in raw.columns:
            return column
    raise ValueError(f"No accepted option price column found. Expected one of: {accepted_columns}")


def _select_market_options(
    options: pd.DataFrame,
    clean_data: pd.DataFrame,
    test_positions: list[int],
    config: dict,
    logger: logging.Logger | None = None,
) -> tuple[dict[str, OptionSelection], pd.DataFrame]:
    date_column = config["preprocessing"]["date_column"]
    price_column = config["preprocessing"]["price_column"]
    target_maturity = int(config["options"]["target_maturity_trading_days"])
    strikes_per_type = int(config["options"]["strikes_per_option_type"])
    required_test_days = int(config["options"]["test_days"])
    test_dates = set(pd.to_datetime(clean_data.iloc[test_positions][date_column]))
    last_stock_date = pd.Timestamp(clean_data[date_column].iloc[-1])
    approx_expiration = last_stock_date + pd.tseries.offsets.BDay(target_maturity)

    common_expiration = _select_common_expiration(
        options=options,
        test_dates=test_dates,
        approx_expiration=approx_expiration,
        strikes_per_type=strikes_per_type,
        required_test_days=required_test_days,
    )

    selection: dict[str, OptionSelection] = {}
    filtered_frames = []
    for option_type in ["call", "put"]:
        subset = options[
            (options["OptionType"] == option_type)
            & (options["Date"].isin(test_dates))
            & (options["Expiration"] == common_expiration)
        ].copy()
        if subset.empty:
            raise ValueError(f"No {option_type} option observations are available on the configured test dates")
        strike_counts = subset.groupby("Strike")["Date"].nunique().sort_values(ascending=False)
        eligible_strikes = strike_counts[strike_counts >= min(len(test_dates), required_test_days)].index.to_numpy(dtype=float)
        if len(eligible_strikes) < strikes_per_type:
            raise ValueError(
                f"Expiration {common_expiration.date()} has only {len(eligible_strikes)} fully covered "
                f"{option_type} strikes; need {strikes_per_type}"
            )
        spot_reference = float(clean_data[price_column].iloc[-1])
        selected_strikes = _choose_strikes_near_moneyness(eligible_strikes, spot_reference, strikes_per_type)
        option_filtered = subset[subset["Strike"].isin(selected_strikes)].copy()
        selection[option_type] = OptionSelection(
            option_type=option_type,
            expiration=common_expiration,
            strikes=[float(strike) for strike in selected_strikes],
            source="market_csv",
        )
        filtered_frames.append(option_filtered)
        if logger:
            logger.info("Selected %s expiration=%s strikes=%s", option_type, common_expiration.date(), selected_strikes)

    filtered = pd.concat(filtered_frames, ignore_index=True)
    return selection, filtered


def _select_common_expiration(
    options: pd.DataFrame,
    test_dates: set[pd.Timestamp],
    approx_expiration: pd.Timestamp,
    strikes_per_type: int,
    required_test_days: int,
) -> pd.Timestamp:
    candidates = sorted(options["Expiration"].dropna().unique(), key=lambda value: abs(pd.Timestamp(value) - approx_expiration))
    required_observations = min(len(test_dates), required_test_days)
    incomplete: list[str] = []

    for expiration_value in candidates:
        expiration = pd.Timestamp(expiration_value)
        expiry_subset = options[(options["Expiration"] == expiration) & (options["Date"].isin(test_dates))]
        coverage = {}
        for option_type in ["call", "put"]:
            type_subset = expiry_subset[expiry_subset["OptionType"] == option_type]
            fully_covered = type_subset.groupby("Strike")["Date"].nunique()
            coverage[option_type] = int((fully_covered >= required_observations).sum())
        if coverage["call"] >= strikes_per_type and coverage["put"] >= strikes_per_type:
            return expiration
        incomplete.append(f"{expiration.date()} call={coverage['call']} put={coverage['put']}")

    raise ValueError(
        "No common option expiration has complete call and put coverage for "
        f"{strikes_per_type} strikes across {required_observations} test dates. "
        f"Candidate coverage: {', '.join(incomplete)}"
    )


def _choose_strikes_near_moneyness(strikes: np.ndarray, spot: float, count: int) -> list[float]:
    if len(strikes) < count:
        raise ValueError(f"Need at least {count} strikes but only found {len(strikes)}")
    ordered = sorted([float(strike) for strike in strikes], key=lambda strike: (abs(strike / spot - 1.0), strike))
    selected = sorted(ordered[:count])
    return selected


def _generate_synthetic_option_data(
    clean_data: pd.DataFrame,
    test_positions: list[int],
    target_maturity: int,
    config: dict,
    risk_free_rate: float,
) -> tuple[pd.DataFrame, dict[str, OptionSelection]]:
    date_column = config["preprocessing"]["date_column"]
    price_column = config["preprocessing"]["price_column"]
    trading_days_per_year = int(config["project"]["trading_days_per_year"])
    moneyness_grid = [float(value) for value in config["options"]["moneyness_grid"]]
    last_stock_date = pd.Timestamp(clean_data[date_column].iloc[-1])
    expiration = last_stock_date + pd.tseries.offsets.BDay(target_maturity)
    reference_spot = float(clean_data[price_column].iloc[-1])
    strikes = sorted([round(reference_spot * moneyness / 5.0) * 5.0 for moneyness in moneyness_grid])
    synthetic_sigma = _historical_realized_annual_vol(clean_data["DemeanedLogReturn"].iloc[-90:], trading_days_per_year)

    rows = []
    last_position = len(clean_data) - 1
    for position in test_positions:
        date = pd.Timestamp(clean_data[date_column].iloc[position])
        spot = float(clean_data[price_column].iloc[position])
        trading_days_to_expiry = max(1, target_maturity + (last_position - position))
        time_to_maturity = trading_days_to_expiry / trading_days_per_year
        for option_type in ["call", "put"]:
            for strike in strikes:
                theoretical = black_scholes_merton_price(
                    spot=spot,
                    strike=float(strike),
                    time_to_maturity=time_to_maturity,
                    rate=risk_free_rate,
                    sigma_annual=synthetic_sigma,
                    option_type=option_type,
                )
                deterministic_noise = 0.015 * theoretical * np.sin(0.17 * position + 0.03 * strike)
                market_price = max(theoretical + deterministic_noise, 0.01)
                rows.append(
                    {
                        "Date": date,
                        "Expiration": expiration,
                        "OptionType": option_type,
                        "Strike": float(strike),
                        "MarketPrice": float(market_price),
                    }
                )

    options = pd.DataFrame(rows)
    selection = {
        option_type: OptionSelection(
            option_type=option_type,
            expiration=expiration,
            strikes=[float(strike) for strike in strikes],
            source="synthetic_for_pipeline_validation",
        )
        for option_type in ["call", "put"]
    }
    return options, selection


def _historical_realized_annual_vol(returns: pd.Series, trading_days_per_year: int) -> float:
    daily = float(pd.Series(returns).std(ddof=1))
    return daily * float(np.sqrt(trading_days_per_year))


def _save_selected_strikes(selection: dict[str, OptionSelection], config: dict) -> None:
    rows = []
    for option_type, selected in selection.items():
        for strike in selected.strikes:
            rows.append(
                {
                    "OptionType": option_type,
                    "Expiration": selected.expiration.date().isoformat(),
                    "Strike": strike,
                    "Source": selected.source,
                }
            )
    output_path = ensure_parent_directory(config["options"]["selected_strikes_output"])
    pd.DataFrame(rows).to_csv(output_path, index=False)
