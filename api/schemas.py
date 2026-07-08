from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class MarketSyncRequest(BaseModel):
    ticker: str = Field(default="AAPL", min_length=1, max_length=10)
    range: Literal["1mo", "3mo", "6mo", "1y", "2y", "5y", "max"] = "1y"

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        ticker = value.strip().upper()
        if not ticker.replace("-", "").replace(".", "").isalnum():
            raise ValueError("ticker contains unsupported characters")
        return ticker


class PricingRequest(BaseModel):
    ticker: str = "AAPL"
    option_type: Literal["call", "put"] = "call"
    spot: float = Field(gt=0)
    strike: float = Field(gt=0)
    days_to_expiry: int = Field(default=30, ge=1, le=3650)
    volatility: float = Field(default=0.25, ge=0, le=5)
    risk_free_rate: float = Field(default=0.045, ge=-0.2, le=1)


class ScenarioRequest(BaseModel):
    ticker: str = "AAPL"
    spot_shock: float = Field(default=-0.05, ge=-0.5, le=0.5)
    volatility_shock: float = Field(default=0.10, ge=-0.9, le=3.0)
    rate_shock_bps: int = Field(default=25, ge=-1000, le=1000)
