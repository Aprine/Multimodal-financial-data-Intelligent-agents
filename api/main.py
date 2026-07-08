from __future__ import annotations

import csv
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WEB_DEPS = PROJECT_ROOT / ".webdeps"
if WEB_DEPS.exists() and str(WEB_DEPS) not in sys.path:
    sys.path.insert(0, str(WEB_DEPS))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.dashboard import build_dashboard
from api.market import fetch_yahoo_history, history_exists, save_history
from api.schemas import MarketSyncRequest, PricingRequest, ScenarioRequest
from src.pricing.bsm import black_scholes_merton_price


app = FastAPI(
    title="FinGraph Intelligence API",
    version="1.0.0",
    description="美股期权知识图谱与数值定价决策 API",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "fingraph-api", "version": app.version}


@app.get("/api/dashboard")
def dashboard(ticker: str = "AAPL") -> dict:
    normalized = ticker.strip().upper()
    try:
        if not history_exists(normalized):
            frame, _ = fetch_yahoo_history(normalized, "1y")
            save_history(normalized, frame)
        return build_dashboard(normalized)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/market/sync")
def sync_market(request: MarketSyncRequest) -> dict:
    try:
        frame, meta = fetch_yahoo_history(request.ticker, request.range)
        path = save_history(request.ticker, frame)
        return {
            "status": "synced",
            "ticker": request.ticker,
            "rows": len(frame),
            "asOf": str(frame["Date"].iloc[-1]),
            "currency": meta.get("currency", "USD"),
            "exchange": meta.get("exchangeName", "US"),
            "path": str(path.relative_to(PROJECT_ROOT)),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/data/import")
async def import_dataset(file: UploadFile = File(...)) -> dict:
    """Validate and store a CSV/JSON research dataset (maximum 50 MB)."""
    original_name = file.filename or "dataset"
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(original_name).name)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in {".csv", ".json"}:
        raise HTTPException(status_code=415, detail="仅支持 CSV 或 JSON 文件")
    content = await file.read(50 * 1024 * 1024 + 1)
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="文件不能超过 50 MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=422, detail="文件必须使用 UTF-8 编码") from exc

    try:
        if suffix == ".csv":
            reader = csv.DictReader(io.StringIO(text))
            columns = list(reader.fieldnames or [])
            rows = sum(1 for _ in reader)
        else:
            payload = json.loads(text)
            records = payload if isinstance(payload, list) else [payload]
            rows = len(records)
            columns = sorted({key for item in records[:100] if isinstance(item, dict) for key in item.keys()})
    except (csv.Error, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=f"数据解析失败: {exc}") from exc
    if rows < 1:
        raise HTTPException(status_code=422, detail="文件中没有可导入的数据行")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target_dir = PROJECT_ROOT / "data" / "imports"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{timestamp}_{safe_name}"
    target.write_bytes(content)
    return {
        "status": "imported",
        "filename": original_name,
        "rows": rows,
        "columns": columns,
        "storedAs": str(target.relative_to(PROJECT_ROOT)),
    }


@app.post("/api/analysis/price")
def price_option(request: PricingRequest) -> dict:
    maturity = request.days_to_expiry / 252.0
    price = black_scholes_merton_price(
        spot=request.spot,
        strike=request.strike,
        time_to_maturity=maturity,
        rate=request.risk_free_rate,
        sigma_annual=request.volatility,
        option_type=request.option_type,
    )
    bumped = black_scholes_merton_price(
        spot=request.spot * 1.01,
        strike=request.strike,
        time_to_maturity=maturity,
        rate=request.risk_free_rate,
        sigma_annual=request.volatility,
        option_type=request.option_type,
    )
    return {"price": round(price, 4), "deltaApprox": round((bumped - price) / (request.spot * 0.01), 4), "method": "Black-Scholes-Merton"}


@app.post("/api/analysis/scenario")
def scenario(request: ScenarioRequest) -> dict:
    base = build_dashboard(request.ticker)
    spot = float(base["quote"]["price"])
    vol = float(base["analysis"]["annualVolatility"]) / 100.0
    shocked_spot = spot * (1.0 + request.spot_shock)
    shocked_vol = max(0.01, vol * (1.0 + request.volatility_shock))
    loss = request.spot_shock * 100 * 0.72 - request.volatility_shock * 100 * 0.11
    return {
        "ticker": request.ticker.upper(),
        "baseSpot": round(spot, 2),
        "shockedSpot": round(shocked_spot, 2),
        "baseVolatility": round(vol * 100, 2),
        "shockedVolatility": round(shocked_vol * 100, 2),
        "portfolioImpact": round(loss, 2),
        "riskLevel": "高" if loss < -5 else "中" if loss < -2 else "低",
    }


DIST_DIR = PROJECT_ROOT / "web" / "dist"
if DIST_DIR.exists():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(DIST_DIR / "index.html")
