from __future__ import annotations

import logging
from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.utils import ensure_parent_directory


@dataclass(frozen=True)
class TailSlopeResult:
    side: str
    slope: float
    intercept: float
    r_squared: float
    observations: int
    quantile_cutoff: float


def generate_required_plots(clean_data: pd.DataFrame, config: dict, logger: logging.Logger | None = None) -> pd.DataFrame:
    date_column = config["preprocessing"]["date_column"]
    price_column = config["preprocessing"]["price_column"]
    return_column = "DemeanedLogReturn"

    plot_config = config["plots"]
    _plot_price_series(clean_data, date_column, price_column, plot_config["price_figure"])
    _plot_return_series(clean_data, date_column, return_column, plot_config["returns_figure"])
    histogram = _plot_return_histogram(
        clean_data[return_column].to_numpy(),
        bins=int(plot_config["histogram_bins"]),
        output_path=plot_config["histogram_figure"],
    )
    tail_slopes = _plot_log_linear_tails(
        histogram=histogram,
        tail_quantile=float(plot_config["tail_quantile"]),
        min_tail_points=int(plot_config["min_tail_points"]),
        output_path=plot_config["log_linear_tail_figure"],
    )

    tail_table = pd.DataFrame([result.__dict__ for result in tail_slopes])
    tail_output = ensure_parent_directory(plot_config["tail_slope_table"])
    tail_table.to_csv(tail_output, index=False)

    if logger:
        logger.info("Saved price figure to %s", plot_config["price_figure"])
        logger.info("Saved return figure to %s", plot_config["returns_figure"])
        logger.info("Saved return histogram to %s", plot_config["histogram_figure"])
        logger.info("Saved log-linear tail figure to %s", plot_config["log_linear_tail_figure"])
        logger.info("Saved return tail slope table to %s", tail_output)
        if not tail_table.empty:
            logger.info("Tail slope estimates: %s", tail_table.to_dict(orient="records"))

    return tail_table


def _plot_price_series(frame: pd.DataFrame, date_column: str, price_column: str, output_path: str) -> None:
    figure_path = ensure_parent_directory(output_path)
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(frame[date_column], frame[price_column], linewidth=1.0, color="#1f77b4")
    ax.set_title("AAPL Daily Closing Price")
    ax.set_xlabel("Date")
    ax.set_ylabel("Close Price")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)


def _plot_return_series(frame: pd.DataFrame, date_column: str, return_column: str, output_path: str) -> None:
    figure_path = ensure_parent_directory(output_path)
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(frame[date_column], frame[return_column], linewidth=0.75, color="#2ca02c")
    ax.axhline(0.0, color="black", linewidth=0.8, alpha=0.7)
    ax.set_title("AAPL Demeaned Daily Log Returns")
    ax.set_xlabel("Date")
    ax.set_ylabel("Demeaned log return")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)


def _plot_return_histogram(returns: np.ndarray, bins: int, output_path: str) -> pd.DataFrame:
    figure_path = ensure_parent_directory(output_path)
    density, edges = np.histogram(returns, bins=bins, density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    widths = np.diff(edges)

    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.bar(centers, density, width=widths, color="#4c78a8", edgecolor="white", alpha=0.85)
    ax.set_title("AAPL Demeaned Daily Log Return Distribution")
    ax.set_xlabel("Demeaned log return")
    ax.set_ylabel("Probability density")
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)

    return pd.DataFrame({"center": centers, "density": density, "width": widths})


def _plot_log_linear_tails(
    histogram: pd.DataFrame,
    tail_quantile: float,
    min_tail_points: int,
    output_path: str,
) -> list[TailSlopeResult]:
    positive_density = histogram[histogram["density"] > 0].copy()
    if positive_density.empty:
        raise ValueError("Return histogram has no positive-density bins for log-linear tail analysis")

    left_cutoff = float(positive_density["center"].quantile(tail_quantile))
    right_cutoff = float(positive_density["center"].quantile(1.0 - tail_quantile))
    left_tail = positive_density[positive_density["center"] <= left_cutoff].copy()
    right_tail = positive_density[positive_density["center"] >= right_cutoff].copy()

    results: list[TailSlopeResult] = []
    for side, tail, cutoff in (
        ("left", left_tail, left_cutoff),
        ("right", right_tail, right_cutoff),
    ):
        if len(tail) < min_tail_points:
            continue
        slope, intercept, r_squared = _fit_log_density_slope(tail["center"].to_numpy(), tail["density"].to_numpy())
        results.append(
            TailSlopeResult(
                side=side,
                slope=slope,
                intercept=intercept,
                r_squared=r_squared,
                observations=len(tail),
                quantile_cutoff=cutoff,
            )
        )

    figure_path = ensure_parent_directory(output_path)
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.scatter(positive_density["center"], positive_density["density"], s=20, color="#4c78a8", alpha=0.8, label="Histogram density")

    for result in results:
        tail = left_tail if result.side == "left" else right_tail
        x_values = tail["center"].to_numpy()
        y_fit = np.exp(result.intercept + result.slope * x_values)
        label = f"{result.side} tail slope={result.slope:.2f}, R²={result.r_squared:.2f}"
        ax.plot(x_values, y_fit, linewidth=2.0, label=label)

    ax.set_yscale("log")
    ax.set_title("AAPL Return Distribution: Log-Linear Tail Check")
    ax.set_xlabel("Demeaned log return")
    ax.set_ylabel("Probability density, log scale")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)

    return results


def _fit_log_density_slope(x_values: np.ndarray, densities: np.ndarray) -> tuple[float, float, float]:
    if len(x_values) != len(densities):
        raise ValueError("x_values and densities must have the same length")
    if len(x_values) < 2:
        raise ValueError("At least two observations are required to fit a tail slope")

    log_density = np.log(densities)
    slope, intercept = np.polyfit(x_values, log_density, deg=1)
    fitted = intercept + slope * x_values
    residual_sum_squares = float(np.sum((log_density - fitted) ** 2))
    total_sum_squares = float(np.sum((log_density - np.mean(log_density)) ** 2))
    r_squared = 1.0 - residual_sum_squares / total_sum_squares if total_sum_squares > 0 else np.nan
    return float(slope), float(intercept), float(r_squared)
