"""Cached-friendly orchestration for market, statement, peer and benchmark data."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Any, Callable

import pandas as pd

from modules.data_fetcher import (
    StockDataError,
    fetch_annual_financial_history,
    fetch_company_news,
    fetch_company_profile,
    fetch_financial_data,
    fetch_stock_history,
)
from modules.research_engine import BENCHMARKS, enrich_financial_trends, peer_symbols, safe_number


LOGGER = logging.getLogger("finsight.data")


@dataclass(slots=True)
class ResearchBundle:
    symbol: str
    market: str
    period: str
    profile: dict[str, Any] = field(default_factory=dict)
    history: pd.DataFrame = field(default_factory=pd.DataFrame)
    annuals: pd.DataFrame = field(default_factory=pd.DataFrame)
    financial_latest: dict[str, float | None] = field(default_factory=dict)
    news: list[dict[str, Any]] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)
    loaded_at: str = ""


def fetch_research_bundle(symbol: str, market: str, period: str = "5y") -> ResearchBundle:
    """Fetch channels sequentially and degrade without crashing the process.

    Sequential requests are intentional: public providers rate-limit bursty
    traffic, and a Streamlit session should never create a native thread burst.
    """
    bundle = ResearchBundle(symbol=symbol, market=market, period=period)
    jobs: dict[str, Callable[[], Any]] = {
        "profile": lambda: fetch_company_profile(symbol),
        "history": lambda: fetch_stock_history(symbol, period),
        "annuals": lambda: fetch_annual_financial_history(symbol),
        "financial_latest": lambda: fetch_financial_data(symbol),
        "news": lambda: fetch_company_news(symbol, limit=10),
    }
    for name, loader in jobs.items():
        try:
            setattr(bundle, name, loader())
        except Exception as error:  # channel-level degradation is intentional
            bundle.errors[name] = str(error)
            LOGGER.warning("%s channel failed for %s: %s", name, symbol, error)

    if bundle.history.empty:
        raise StockDataError(bundle.errors.get("history") or f"No price data found for {symbol}.")
    if not bundle.annuals.empty:
        bundle.annuals = enrich_financial_trends(bundle.annuals)
    provider = str(bundle.profile.get("data_provider") or bundle.history.attrs.get("data_provider") or "Yahoo Finance")
    bundle.sources.append(provider)
    if not bundle.annuals.empty:
        bundle.sources.append(str(bundle.annuals.attrs.get("data_provider") or "Yahoo Finance annual statements"))
    if bundle.news:
        bundle.sources.append("Yahoo Finance headlines")
    bundle.loaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return bundle


def fetch_benchmark_history(market: str, period: str = "5y") -> tuple[str, str, pd.DataFrame]:
    symbol, label = BENCHMARKS.get(market, BENCHMARKS["US"])
    try:
        frame = fetch_stock_history(symbol, period)
    except Exception:
        frame = pd.DataFrame()
    return symbol, label, frame


def aligned_performance(stock: pd.DataFrame, benchmark: pd.DataFrame) -> pd.DataFrame:
    if stock.empty or benchmark.empty:
        return pd.DataFrame()
    joined = pd.concat(
        [pd.to_numeric(stock["Close"], errors="coerce").rename("stock"),
         pd.to_numeric(benchmark["Close"], errors="coerce").rename("benchmark")],
        axis=1,
    ).dropna()
    if joined.empty:
        return joined
    return joined / joined.iloc[0] * 100


def fetch_peer_comparison(symbol: str, market: str) -> pd.DataFrame:
    """Return a small, explicit comparable set plus a median row.

    Peers are selected from a curated industry set when available; otherwise a
    same-market liquid set is shown and clearly labelled as a market reference.
    """
    symbols = (symbol, *peer_symbols(symbol, market))

    def one(item: str) -> dict[str, Any]:
        try:
            info = fetch_company_profile(item)
            return {
                "symbol": item,
                "company": info.get("company_name") or item,
                "revenue_growth": safe_number(info.get("revenueGrowth")),
                "net_margin": safe_number(info.get("profitMargins")),
                "roe": safe_number(info.get("returnOnEquity")),
                "debt_to_equity": safe_number(info.get("debtToEquity")),
                "trailing_pe": safe_number(info.get("trailing_pe")),
                "forward_pe": safe_number(info.get("forward_pe")),
                "beta": safe_number(info.get("beta")),
            }
        except Exception:
            return {"symbol": item, "company": item}

    rows = [one(item) for item in symbols]
    frame = pd.DataFrame(rows).set_index("symbol")
    numeric = frame.select_dtypes(include="number")
    if not numeric.empty:
        median = numeric.median(numeric_only=True).to_dict()
        frame.loc["MEDIAN", "company"] = "Peer median"
        for key, value in median.items():
            frame.loc["MEDIAN", key] = value
    return frame
