from __future__ import annotations

import csv
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TICKER_PATTERN = re.compile(r"^[A-Z0-9.-]{1,10}$")


def _stock_path(ticker: str) -> Path:
    ticker = _normalize_ticker(ticker)
    if ticker == "AAPL":
        return PROJECT_ROOT / "data" / "raw" / "AAPL" / "stock" / "history_daily.csv"
    return PROJECT_ROOT / "data" / "raw" / ticker / "stock" / "history_daily.csv"


def _normalize_ticker(ticker: str) -> str:
    normalized = ticker.strip().upper()
    if not TICKER_PATTERN.fullmatch(normalized):
        raise ValueError("Invalid US ticker symbol")
    return normalized


def history_exists(ticker: str) -> bool:
    return _stock_path(ticker).exists()


def load_history(ticker: str = "AAPL") -> pd.DataFrame:
    ticker = _normalize_ticker(ticker)
    path = _stock_path(ticker)
    if not path.exists():
        raise FileNotFoundError(f"Local history not found: {path}")
    frame = pd.read_csv(path)
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
    frame["Close"] = pd.to_numeric(frame["Close"], errors="coerce")
    return frame.dropna(subset=["Date", "Close"]).sort_values("Date")


def fetch_yahoo_history(ticker: str, range_: str = "1y") -> tuple[pd.DataFrame, dict]:
    ticker = _normalize_ticker(ticker)
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{quote(ticker)}?range={quote(range_)}&interval=1d&events=div%2Csplits"
    )
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 FinGraph/1.0"})
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.load(response)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Yahoo Finance request failed: {exc}") from exc

    chart = payload.get("chart", {})
    if chart.get("error"):
        raise RuntimeError(str(chart["error"]))
    result = (chart.get("result") or [None])[0]
    if not result:
        raise RuntimeError("Yahoo Finance returned no chart data")

    timestamps = result.get("timestamp") or []
    quote_rows = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    adjclose_rows = ((result.get("indicators") or {}).get("adjclose") or [{}])[0]
    adjclose = adjclose_rows.get("adjclose") or quote_rows.get("close") or []
    rows: list[dict] = []
    for index, timestamp in enumerate(timestamps):
        close = _at(quote_rows.get("close"), index)
        if close is None:
            continue
        rows.append(
            {
                "Date": datetime.fromtimestamp(timestamp, tz=timezone.utc).date().isoformat(),
                "Open": _at(quote_rows.get("open"), index),
                "High": _at(quote_rows.get("high"), index),
                "Low": _at(quote_rows.get("low"), index),
                "Close": close,
                "Adj Close": _at(adjclose, index),
                "Volume": _at(quote_rows.get("volume"), index),
            }
        )
    if not rows:
        raise RuntimeError("Yahoo Finance returned an empty history")
    frame = pd.DataFrame(rows)
    meta = result.get("meta") or {}
    return frame, meta


def save_history(ticker: str, frame: pd.DataFrame) -> Path:
    path = _stock_path(ticker)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, quoting=csv.QUOTE_MINIMAL)
    return path


def _at(values: list | None, index: int):
    if not values or index >= len(values):
        return None
    value = values[index]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
