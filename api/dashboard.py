from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from api.market import PROJECT_ROOT, history_exists, load_history


ENTITY_COLORS = {
    "stock": "cyan",
    "option": "violet",
    "model": "blue",
    "factor": "amber",
    "risk": "rose",
}


def build_dashboard(ticker: str = "AAPL") -> dict:
    ticker = ticker.upper()
    history = load_history(ticker)
    requested_ticker_has_local_data = history_exists(ticker)
    display_history = history.tail(160).copy()
    close = display_history["Close"].astype(float)
    returns = close.pct_change().dropna()
    last = float(close.iloc[-1])
    previous = float(close.iloc[-2])
    change = (last / previous - 1.0) * 100.0
    annual_vol = float(returns.tail(90).std(ddof=1) * math.sqrt(252)) if len(returns) > 20 else 0.25
    momentum = float(close.iloc[-1] / close.iloc[max(0, len(close) - 21)] - 1.0)
    risk_score = int(np.clip(35 + annual_vol * 120 - momentum * 85, 12, 92))

    price_series = [
        {"date": row.Date.strftime("%m-%d"), "value": round(float(row.Close), 2)}
        for row in display_history.tail(48).itertuples(index=False)
    ]
    vol_series = []
    rolling = close.pct_change().rolling(20).std() * math.sqrt(252) * 100
    for row, value in zip(display_history.tail(48).itertuples(index=False), rolling.tail(48)):
        if pd.notna(value):
            vol_series.append({"date": row.Date.strftime("%m-%d"), "value": round(float(value), 2)})

    options = _load_option_snapshot(ticker, last)
    graph = _build_graph(ticker, last, annual_vol, risk_score, options)
    model_rows = _load_model_rows()
    warnings = _risk_warnings(risk_score, annual_vol, momentum)
    recommendation = _recommendation(risk_score, momentum, annual_vol)
    return {
        "ticker": ticker,
        "quote": {
            "name": _company_name(ticker),
            "price": round(last, 2),
            "changePercent": round(change, 2),
            "asOf": display_history["Date"].iloc[-1].date().isoformat(),
            "source": "本地 Yahoo 快照" if requested_ticker_has_local_data else "AAPL 演示回退",
        },
        "metrics": {
            "nodes": len(graph["nodes"]),
            "relations": len(graph["edges"]),
            "density": round(len(graph["edges"]) / max(len(graph["nodes"]) * (len(graph["nodes"]) - 1), 1) * 100, 1),
            "coreNodes": sum(1 for node in graph["nodes"] if node.get("level", 3) <= 1),
            "alerts": len(warnings),
        },
        "graph": graph,
        "series": {"price": price_series, "volatility": vol_series},
        "relationshipMix": [
            {"name": "定价依赖", "value": 38, "color": "#6c5ce7"},
            {"name": "市场关联", "value": 27, "color": "#00d5c7"},
            {"name": "风险传导", "value": 21, "color": "#ff5e7a"},
            {"name": "宏观影响", "value": 14, "color": "#ffb547"},
        ],
        "models": model_rows,
        "warnings": warnings,
        "decision": recommendation,
        "analysis": {
            "annualVolatility": round(annual_vol * 100, 2),
            "momentum20d": round(momentum * 100, 2),
            "riskScore": risk_score,
            "confidence": 86,
        },
    }


def _load_option_snapshot(ticker: str, spot: float) -> list[dict]:
    if ticker == "AAPL":
        path = PROJECT_ROOT / "data" / "raw" / "AAPL" / "options" / "aapl_options_yahoo_20260618_selected_long.csv"
        if path.exists():
            frame = pd.read_csv(path)
            frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
            frame = frame.dropna(subset=["Date", "Strike", "OptionType"]).sort_values("Date")
            latest = frame[frame["Date"] == frame["Date"].max()]
            nearest = latest.assign(distance=(latest["Strike"].astype(float) - spot).abs()).sort_values("distance")
            result = []
            for row in nearest.groupby("OptionType", group_keys=False).head(4).itertuples(index=False):
                result.append({"type": str(row.OptionType), "strike": float(row.Strike), "last": float(row.Last)})
            if result:
                return result
    strikes = [round(spot * ratio / 5) * 5 for ratio in (0.9, 0.95, 1.0, 1.05, 1.1)]
    return [{"type": option_type, "strike": strike, "last": max(abs(spot - strike) * 0.35 + 4, 1)} for option_type in ("call", "put") for strike in strikes]


def _build_graph(ticker: str, spot: float, annual_vol: float, risk_score: int, options: list[dict]) -> dict:
    nodes = [
        _node("stock", ticker, f"${spot:.2f}", "stock", 0, 600, 360, risk_score, "核心标的"),
        _node("options", "期权链", f"{len(options)} 个活跃合约", "option", 1, 350, 240, 34, "衍生品"),
        _node("models", "定价引擎", "4 种数值方法", "model", 1, 845, 235, 18, "模型集群"),
        _node("vol", "隐含波动率", f"{annual_vol * 100:.1f}%", "risk", 1, 835, 490, min(95, risk_score + 7), "风险因子"),
        _node("macro", "宏观因子", "利率 · VIX · 行业", "factor", 1, 355, 500, 52, "外部因子"),
        _node("bsm", "BSM", "解析解", "model", 2, 1035, 145, 12, "定价模型"),
        _node("mc", "Monte Carlo", "100K paths", "model", 2, 1110, 260, 20, "定价模型"),
        _node("garch", "GARCH(1,1)", "波动率预测", "model", 2, 1040, 500, 28, "波动率模型"),
        _node("rate", "US 10Y", "4.50%", "factor", 2, 180, 445, 46, "宏观因子"),
        _node("vix", "VIX", "波动率指数", "risk", 2, 195, 565, 63, "市场风险"),
        _node("signal", "风险信号", f"评分 {risk_score}", "risk", 2, 650, 620, risk_score, "决策输出"),
    ]
    option_positions = [(150, 145), (260, 115), (255, 310), (135, 330), (455, 95), (490, 355)]
    for index, option in enumerate(options[:6]):
        side = "C" if option["type"].lower().startswith("c") else "P"
        strike = float(option["strike"])
        x, y = option_positions[index]
        nodes.append(_node(f"opt-{index}", f"{side} {strike:.0f}", f"${option['last']:.2f}", "option", 2, x, y, 25 + index * 5, "期权合约"))

    edge_defs = [
        ("stock", "options", "派生", 0.92, True), ("stock", "models", "输入定价", 0.88, True),
        ("stock", "vol", "收益驱动", 0.84, True), ("macro", "stock", "市场影响", 0.71, False),
        ("models", "bsm", "解析估值", 0.78, False), ("models", "mc", "仿真估值", 0.74, False),
        ("vol", "garch", "条件方差", 0.86, True), ("rate", "macro", "利率传导", 0.69, False),
        ("vix", "macro", "风险溢价", 0.76, True), ("vol", "signal", "风险聚合", 0.91, True),
        ("stock", "signal", "趋势输入", 0.80, True), ("options", "signal", "偏斜输入", 0.77, False),
    ]
    for index in range(min(6, len(options))):
        edge_defs.append(("options", f"opt-{index}", "包含", 0.52 + index * 0.04, index in (1, 4)))
        edge_defs.append((f"opt-{index}", "vol", "隐波", 0.46 + index * 0.03, False))
    edges = [
        {"id": f"e-{index}", "source": source, "target": target, "label": label, "strength": strength, "highlighted": highlighted}
        for index, (source, target, label, strength, highlighted) in enumerate(edge_defs)
    ]
    return {"nodes": nodes, "edges": edges}


def _node(id_: str, label: str, value: str, type_: str, level: int, x: int, y: int, risk: int, category: str) -> dict:
    return {"id": id_, "label": label, "value": value, "type": type_, "level": level, "x": x, "y": y, "risk": int(risk), "category": category, "color": ENTITY_COLORS[type_]}


def _load_model_rows() -> list[dict]:
    path = PROJECT_ROOT / "outputs" / "tables" / "pricing_method_comparison.csv"
    if not path.exists():
        return []
    frame = pd.read_csv(path).sort_values("RMSE").head(6)
    return [
        {"name": str(row.PricingMethod), "volatility": str(row.VolatilityModel).upper(), "rmse": round(float(row.RMSE), 4), "mae": round(float(row.MAE), 4)}
        for row in frame.itertuples(index=False)
    ]


def _risk_warnings(score: int, volatility: float, momentum: float) -> list[dict]:
    warnings = []
    if volatility > 0.22:
        warnings.append({"level": "high", "title": "波动率抬升", "detail": f"90 日年化波动率达到 {volatility * 100:.1f}%"})
    if abs(momentum) > 0.04:
        warnings.append({"level": "medium", "title": "短期动量偏离", "detail": f"20 日动量 {momentum * 100:+.1f}%"})
    warnings.append({"level": "low", "title": "模型分歧可控", "detail": "SMA + Euler 在当前样本中 RMSE 最低"})
    return warnings


def _recommendation(score: int, momentum: float, volatility: float) -> dict:
    if score >= 70:
        action, tone = "降低方向敞口", "defensive"
        summary = "风险信号偏强，优先使用价差结构控制 Vega 与尾部损失。"
    elif momentum > 0.02:
        action, tone = "谨慎看多", "positive"
        summary = "趋势保持正向，但波动率不低，建议以牛市价差替代裸多。"
    else:
        action, tone = "中性观察", "neutral"
        summary = "方向信号尚未形成共振，等待价格与波动率确认。"
    return {"action": action, "tone": tone, "summary": summary, "confidence": 86}


def _company_name(ticker: str) -> str:
    return {"AAPL": "Apple Inc.", "MSFT": "Microsoft Corp.", "NVDA": "NVIDIA Corp.", "TSLA": "Tesla Inc.", "SPY": "SPDR S&P 500 ETF"}.get(ticker, ticker)
