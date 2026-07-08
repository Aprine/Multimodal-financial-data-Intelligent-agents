from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.pricing.bsm import black_scholes_merton_price
from src.pricing.euler import euler_maruyama_gbm_price
from src.pricing.mc_closed_form import monte_carlo_gbm_price
from src.pricing.milstein import milstein_gbm_price
from src.utils import ensure_parent_directory


def run_rolling_option_evaluation(
    clean_data: pd.DataFrame,
    spot_volatility_table: pd.DataFrame,
    option_market_data: pd.DataFrame,
    test_positions: list[int],
    risk_free_rate: float | pd.DataFrame,
    config: dict,
    logger: logging.Logger | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    date_column = config["preprocessing"]["date_column"]
    price_column = config["preprocessing"]["price_column"]
    trading_days_per_year = int(config["project"]["trading_days_per_year"])
    base_seed = int(config["project"]["random_seed"])

    vol_by_date = spot_volatility_table.copy()
    vol_by_date[date_column] = pd.to_datetime(vol_by_date[date_column])
    vol_by_date = vol_by_date.set_index(date_column)

    options = option_market_data.copy()
    options["Date"] = pd.to_datetime(options["Date"])
    options["Expiration"] = pd.to_datetime(options["Expiration"])

    pricing_rows = []
    for test_rank, position in enumerate(test_positions):
        current_date = pd.Timestamp(clean_data[date_column].iloc[position])
        spot = float(clean_data[price_column].iloc[position])
        current_rate = _risk_free_rate_for_date(risk_free_rate, current_date)
        daily_options = options[options["Date"] == current_date]
        if daily_options.empty:
            if logger:
                logger.warning("No option market rows for test date %s", current_date.date())
            continue

        for option_row in daily_options.itertuples(index=False):
            option_type = str(option_row.OptionType).lower()
            strike = float(option_row.Strike)
            market_price = float(option_row.MarketPrice)
            source = str(getattr(option_row, "Source", "market_csv"))
            market_price_source = str(getattr(option_row, "MarketPriceSource", "MarketPrice"))
            expiration = pd.Timestamp(option_row.Expiration)
            days_to_maturity = _trading_days_to_expiration(clean_data, date_column, position, expiration)
            time_to_maturity = days_to_maturity / trading_days_per_year
            for vol_model, sigma_column in _volatility_columns().items():
                sigma_annual = float(vol_by_date.loc[current_date, sigma_column])
                if not np.isfinite(sigma_annual) or sigma_annual <= 0:
                    raise ValueError(f"Invalid annualized volatility {sigma_annual} for {vol_model} on {current_date.date()}")
                for pricing_method in config["pricing"]["methods"]:
                    seed = base_seed + 10_000 * test_rank + int(round(strike * 10)) + _method_seed_offset(pricing_method)
                    model_price, standard_error = _price_with_method(
                        method=pricing_method,
                        spot=spot,
                        strike=strike,
                        time_to_maturity=time_to_maturity,
                        rate=current_rate,
                        sigma_annual=sigma_annual,
                        option_type=option_type,
                        config=config,
                        seed=seed,
                    )
                    if model_price < -1e-10:
                        raise ValueError(f"Negative model price produced by {pricing_method}: {model_price}")
                    error = market_price - float(model_price)
                    pricing_rows.append(
                        {
                            "Date": current_date.date().isoformat(),
                            "TestRank": test_rank + 1,
                            "OptionType": option_type,
                            "Expiration": pd.Timestamp(option_row.Expiration).date().isoformat(),
                            "DaysToMaturity": days_to_maturity,
                            "T": time_to_maturity,
                            "Spot": spot,
                            "Strike": strike,
                            "Moneyness": spot / strike,
                            "RiskFreeRate": current_rate,
                            "VolatilityModel": vol_model,
                            "SigmaAnnual": sigma_annual,
                            "PricingMethod": pricing_method,
                            "MarketPrice": market_price,
                            "MarketPriceSource": market_price_source,
                            "ModelPrice": max(float(model_price), 0.0),
                            "Error": error,
                            "SquaredError": error**2,
                            "MCStandardError": standard_error,
                            "OptionDataSource": source,
                        }
                    )

    results = pd.DataFrame(pricing_rows)
    if results.empty:
        raise ValueError("No pricing results were produced. Check option market data coverage on test dates.")

    call_results = results[results["OptionType"] == "call"].copy()
    put_results = results[results["OptionType"] == "put"].copy()
    _validate_result_dimensions(results, config)
    method_comparison = _build_method_comparison(results)
    rmse_summary = _build_rmse_summary(results)

    _save_outputs(call_results, put_results, method_comparison, rmse_summary, config)
    _write_analysis_report(results, rmse_summary, config, risk_free_rate)

    if logger:
        logger.info("Saved call option results to %s", config["outputs"]["call_results_table"])
        logger.info("Saved put option results to %s", config["outputs"]["put_results_table"])
        logger.info("Saved method comparison table to %s", config["outputs"]["method_comparison_table"])
        logger.info("Saved RMSE summary table to %s", config["outputs"]["rmse_summary_table"])

    return call_results, put_results, method_comparison, rmse_summary


def _trading_days_to_expiration(
    clean_data: pd.DataFrame,
    date_column: str,
    current_position: int,
    expiration: pd.Timestamp,
) -> int:
    current_date = pd.Timestamp(clean_data[date_column].iloc[current_position])
    if expiration <= current_date:
        return 1

    future_known_dates = pd.to_datetime(clean_data[date_column].iloc[current_position + 1 :])
    known_days = int((future_known_dates <= expiration).sum())
    last_known_date = pd.Timestamp(clean_data[date_column].iloc[-1])
    if expiration > last_known_date:
        first_future_business_day = last_known_date + pd.tseries.offsets.BDay(1)
        market_holidays = _market_holidays(clean_data)
        future_business_days = len(pd.bdate_range(first_future_business_day, expiration).difference(market_holidays))
    else:
        future_business_days = 0
    return max(1, known_days + future_business_days)


def _risk_free_rate_for_date(rate_data: float | pd.DataFrame, current_date: pd.Timestamp) -> float:
    if isinstance(rate_data, pd.DataFrame):
        rates = rate_data.copy()
        rates["Date"] = pd.to_datetime(rates["Date"])
        rates = rates.sort_values("Date")
        eligible = rates[rates["Date"] <= current_date]
        if eligible.empty:
            raise ValueError(f"No risk-free rate observation is available on or before {current_date.date()}")
        return float(eligible["Rate"].iloc[-1])
    return float(rate_data)


def _market_holidays(clean_data: pd.DataFrame) -> pd.DatetimeIndex:
    attrs_config = clean_data.attrs.get("config", {}) if hasattr(clean_data, "attrs") else {}
    holiday_values = attrs_config.get("calendar", {}).get("market_holidays", [])
    return pd.DatetimeIndex(pd.to_datetime(holiday_values))


def _volatility_columns() -> dict[str, str]:
    return {
        "sma": "SMA_AnnualVol",
        "ema": "EMA_AnnualVol",
        "garch": "GARCH_AnnualVol",
    }


def _price_with_method(
    method: str,
    spot: float,
    strike: float,
    time_to_maturity: float,
    rate: float,
    sigma_annual: float,
    option_type: str,
    config: dict,
    seed: int,
) -> tuple[float, float]:
    method = method.lower()
    if method == "bsm":
        price = black_scholes_merton_price(
            spot=spot,
            strike=strike,
            time_to_maturity=time_to_maturity,
            rate=rate,
            sigma_annual=sigma_annual,
            option_type=option_type,
        )
        return float(price), 0.0
    if method == "mc_closed_form":
        result = monte_carlo_gbm_price(
            spot=spot,
            strike=strike,
            time_to_maturity=time_to_maturity,
            rate=rate,
            sigma_annual=sigma_annual,
            option_type=option_type,
            paths=int(config["pricing"]["monte_carlo_paths"]),
            seed=seed,
            antithetic_variates=bool(config["pricing"].get("antithetic_variates", True)),
        )
        return result.price, result.standard_error
    if method == "euler_maruyama":
        result = euler_maruyama_gbm_price(
            spot=spot,
            strike=strike,
            time_to_maturity=time_to_maturity,
            rate=rate,
            sigma_annual=sigma_annual,
            option_type=option_type,
            paths=int(config["pricing"]["monte_carlo_paths"]),
            step_size=float(config["pricing"]["euler_step_size"]),
            seed=seed,
            antithetic_variates=bool(config["pricing"].get("antithetic_variates", True)),
        )
        return result.price, result.standard_error
    if method == "milstein":
        result = milstein_gbm_price(
            spot=spot,
            strike=strike,
            time_to_maturity=time_to_maturity,
            rate=rate,
            sigma_annual=sigma_annual,
            option_type=option_type,
            paths=int(config["pricing"]["monte_carlo_paths"]),
            step_size=float(config["pricing"]["milstein_step_size"]),
            seed=seed,
            antithetic_variates=bool(config["pricing"].get("antithetic_variates", True)),
        )
        return result.price, result.standard_error
    raise ValueError(f"Unsupported pricing method: {method}")


def _build_method_comparison(results: pd.DataFrame) -> pd.DataFrame:
    grouped = results.groupby(["OptionType", "VolatilityModel", "PricingMethod"], as_index=False).agg(
        MeanMarketPrice=("MarketPrice", "mean"),
        MeanModelPrice=("ModelPrice", "mean"),
        MeanError=("Error", "mean"),
        MAE=("Error", lambda values: float(np.mean(np.abs(values)))),
        RMSE=("SquaredError", lambda values: float(np.sqrt(np.mean(values)))),
        Observations=("SquaredError", "size"),
    )
    return grouped.sort_values(["OptionType", "RMSE", "VolatilityModel", "PricingMethod"]).reset_index(drop=True)


def _build_rmse_summary(results: pd.DataFrame) -> pd.DataFrame:
    strike_errors = results.groupby(
        ["OptionType", "VolatilityModel", "PricingMethod", "Strike"],
        as_index=False,
    ).agg(
        StrikeMSE=("SquaredError", "mean"),
        TestDays=("SquaredError", "size"),
    )
    summary = strike_errors.groupby(["OptionType", "VolatilityModel", "PricingMethod"], as_index=False).agg(
        RMSE=("StrikeMSE", lambda values: float(np.sqrt(np.mean(values)))),
        MeanStrikeMSE=("StrikeMSE", "mean"),
        Strikes=("Strike", "nunique"),
        Observations=("TestDays", "sum"),
    )
    return summary.sort_values(["OptionType", "RMSE", "VolatilityModel", "PricingMethod"]).reset_index(drop=True)


def _save_outputs(
    call_results: pd.DataFrame,
    put_results: pd.DataFrame,
    method_comparison: pd.DataFrame,
    rmse_summary: pd.DataFrame,
    config: dict,
) -> None:
    call_results.to_csv(ensure_parent_directory(config["outputs"]["call_results_table"]), index=False)
    put_results.to_csv(ensure_parent_directory(config["outputs"]["put_results_table"]), index=False)
    method_comparison.to_csv(ensure_parent_directory(config["outputs"]["method_comparison_table"]), index=False)
    rmse_summary.to_csv(ensure_parent_directory(config["outputs"]["rmse_summary_table"]), index=False)


def _validate_result_dimensions(results: pd.DataFrame, config: dict) -> None:
    test_days = int(config["options"]["test_days"])
    strikes_per_type = int(config["options"]["strikes_per_option_type"])
    volatility_models = len(config["pricing"]["volatility_models"])
    pricing_methods = len(config["pricing"]["methods"])
    expected_rows_per_type = test_days * strikes_per_type * volatility_models * pricing_methods

    for option_type in ["call", "put"]:
        type_results = results[results["OptionType"] == option_type]
        if len(type_results) != expected_rows_per_type:
            raise ValueError(
                f"Expected {expected_rows_per_type} {option_type} pricing rows, but produced {len(type_results)}. "
                "Check option coverage, volatility models, and pricing methods."
            )
        if type_results["Date"].nunique() != test_days:
            raise ValueError(f"Expected {test_days} {option_type} test dates")
        if type_results["Strike"].nunique() != strikes_per_type:
            raise ValueError(f"Expected {strikes_per_type} {option_type} strikes")

    expected_summary_groups = 2 * volatility_models * pricing_methods
    actual_summary_groups = results.groupby(["OptionType", "VolatilityModel", "PricingMethod"]).ngroups
    if actual_summary_groups != expected_summary_groups:
        raise ValueError(f"Expected {expected_summary_groups} option/method groups, found {actual_summary_groups}")


def _write_analysis_report(results: pd.DataFrame, rmse_summary: pd.DataFrame, config: dict, risk_free_rate: float | pd.DataFrame) -> None:
    best_rows = rmse_summary.sort_values("RMSE").groupby("OptionType", as_index=False).head(1)
    source_values = sorted(set(results.get("OptionDataSource", pd.Series(dtype=str)).dropna().astype(str)))
    source_note = ", ".join(source_values) if source_values else config["options"].get("fallback_mode", "market_csv")
    price_sources = sorted(set(results.get("MarketPriceSource", pd.Series(dtype=str)).dropna().astype(str)))
    price_source_note = ", ".join(price_sources) if price_sources else "MarketPrice"
    rates_used = results["RiskFreeRate"].dropna().astype(float)
    if rates_used.nunique() == 1:
        rate_note = f"annual rate used: {rates_used.iloc[0]:.6f}"
    else:
        rate_note = f"annual rates used: min={rates_used.min():.6f}, max={rates_used.max():.6f}"
    lines = [
        "Option Pricing Numerical Methods Project - Analysis Conclusions",
        "",
        f"Underlying: {config['project']['ticker']}",
        f"Risk-free rate source: {config['risk_free_rate']['source']}; {rate_note}",
        f"Option data mode: {source_note}",
        f"Option market prices: Yahoo Finance contract-level historical chart endpoint; {price_source_note} column used.",
        "Selected expiration: 2026-06-18, chosen for complete call/put coverage across five strikes and ten test dates.",
        "Disclosure: 2026-06-12 is closer to 20 trading days after 2026-05-14, but call and put quote coverage was incomplete on the first test date.",
        "",
        "Best RMSE rows by option type:",
    ]
    for row in best_rows.itertuples(index=False):
        lines.append(
            f"- {row.OptionType}: volatility={row.VolatilityModel}, method={row.PricingMethod}, "
            f"RMSE={row.RMSE:.6f}, observations={row.Observations}"
        )
    lines.extend(
        [
            "",
            "Interpretation notes:",
            "- SMA, EMA, and GARCH are estimated only from information available before each test date.",
            "- SMA, EMA, and GARCH use the 90 trading days before each test date.",
            "- T is converted from remaining trading days using T = days / 252.",
            "- Volatility is annualized using sigma_annual = sigma_daily * sqrt(252).",
            "- Risk-free rates are matched by test date when a local Treasury CSV is available; otherwise the configured fixed rate is used.",
            "- Yahoo Finance is a public data source and not an exchange-certified OPRA dataset.",
            "- If option data mode is synthetic_for_pipeline_validation, results validate the pipeline but are not evidence of market fit.",
        ]
    )
    report_path = ensure_parent_directory(config["outputs"]["analysis_report"])
    report_path.write_text("\n".join(lines), encoding="utf-8")


def _method_seed_offset(method: str) -> int:
    offsets = {
        "bsm": 0,
        "mc_closed_form": 101,
        "euler_maruyama": 202,
        "milstein": 303,
    }
    return offsets.get(method, 999)
