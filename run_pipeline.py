from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
LOCAL_DEPS = PROJECT_ROOT / ".deps"
if LOCAL_DEPS.exists():
    sys.path.insert(0, str(LOCAL_DEPS))

os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / "outputs" / ".matplotlib"))

from src.data_loader import load_risk_free_rate_data, load_stock_history
from src.evaluation import run_rolling_option_evaluation
from src.options_data import build_option_market_data
from src.plotting import generate_required_plots
from src.preprocess import clean_stock_history
from src.utils import ensure_directory, load_config, set_random_seed, setup_logging
from src.volatility.panel import build_spot_volatility_table


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the AAPL option-pricing numerical methods pipeline.")
    parser.add_argument(
        "--config",
        default="config/project_config.yaml",
        help="Path to the YAML configuration file, relative to the project root by default.",
    )
    return parser.parse_args()


def main() -> None:
    os.chdir(PROJECT_ROOT)
    args = parse_args()
    config = load_config(args.config)
    _prepare_directories(config)

    logger = setup_logging(config["outputs"]["run_log"])
    set_random_seed(int(config["project"]["random_seed"]))

    logger.info("Starting option-pricing numerical methods pipeline")
    logger.info("Project root: %s", PROJECT_ROOT)
    logger.info("Configuration file: %s", args.config)

    logger.info("Phase 1: data loading and preprocessing")
    raw_stock = load_stock_history(config, logger=logger)
    clean_stock = clean_stock_history(raw_stock, config, logger=logger)
    clean_stock.attrs["config"] = config

    logger.info("Phase 2: graphical return analysis")
    generate_required_plots(clean_stock, config, logger=logger)

    logger.info("Loading risk-free rate")
    risk_free_rate_data = load_risk_free_rate_data(config, logger=logger)
    risk_free_rate_for_selection = _latest_risk_free_rate(risk_free_rate_data)

    logger.info("Preparing option market data and test window")
    option_market_data, selected_options, test_positions = build_option_market_data(
        clean_data=clean_stock,
        config=config,
        risk_free_rate=risk_free_rate_for_selection,
        logger=logger,
    )
    for option_type, selection in selected_options.items():
        logger.info(
            "Selected %s options: expiration=%s strikes=%s source=%s",
            option_type,
            selection.expiration.date(),
            selection.strikes,
            selection.source,
        )

    logger.info("Phase 3: spot volatility estimation")
    spot_volatility_table = build_spot_volatility_table(
        clean_data=clean_stock,
        test_positions=test_positions,
        config=config,
        logger=logger,
    )

    logger.info("Phase 4 and 5: rolling option pricing and error evaluation")
    run_rolling_option_evaluation(
        clean_data=clean_stock,
        spot_volatility_table=spot_volatility_table,
        option_market_data=option_market_data,
        test_positions=test_positions,
        risk_free_rate=risk_free_rate_data,
        config=config,
        logger=logger,
    )

    logger.info("Phase 6: comparison tables and analysis report saved")
    logger.info("Pipeline completed successfully")


def _prepare_directories(config: dict) -> None:
    for key in ("processed_dir", "figures_dir", "tables_dir", "logs_dir"):
        ensure_directory(config["paths"][key])
    ensure_directory(PROJECT_ROOT / "outputs" / ".matplotlib")


def _latest_risk_free_rate(rate_data) -> float:
    if hasattr(rate_data, "empty"):
        if rate_data.empty:
            raise ValueError("Risk-free rate data frame is empty")
        return float(rate_data["Rate"].iloc[-1])
    return float(rate_data)


if __name__ == "__main__":
    main()
