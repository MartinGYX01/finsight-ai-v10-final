"""Deterministic financial calculations used before any AI explanation.

The functions in this module never call a language model.  Every score and
sentence can therefore be traced to input fields, periods and formulas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

import numpy as np
import pandas as pd


BENCHMARKS = {
    "US": ("^GSPC", "S&P 500"),
    "China A": ("000001.SS", "SSE Composite"),
    "Hong Kong": ("^HSI", "Hang Seng Index"),
    "Malaysia": ("^KLSE", "FTSE Bursa KLCI"),
    "Singapore": ("^STI", "Straits Times Index"),
}

PEER_SETS: dict[str, tuple[str, ...]] = {
    "601138.SS": ("000977.SZ", "002938.SZ", "000938.SZ", "600100.SS"),
    "600519.SS": ("000858.SZ", "000568.SZ", "600809.SS", "002304.SZ"),
    "AAPL": ("MSFT", "GOOGL", "AMZN", "META"),
    "TSLA": ("1211.HK", "RIVN", "GM", "F"),
    "0700.HK": ("9988.HK", "3690.HK", "BIDU", "NTES"),
    "1155.KL": ("1023.KL", "1295.KL", "5819.KL", "1066.KL"),
    "D05.SI": ("O39.SI", "U11.SI", "C6L.SI", "Z74.SI"),
}


@dataclass(frozen=True, slots=True)
class ScoreCard:
    key: str
    score: int | None
    status: str
    evidence: tuple[str, ...]
    formula: str
    missing: tuple[str, ...] = ()


def safe_number(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if np.isfinite(parsed) else None


def safe_divide(numerator: Any, denominator: Any) -> float | None:
    top, bottom = safe_number(numerator), safe_number(denominator)
    if top is None or bottom in (None, 0):
        return None
    return top / bottom


def cagr(values: pd.Series) -> float | None:
    clean = pd.to_numeric(values, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] <= 0 or clean.iloc[-1] <= 0:
        return None
    return float((clean.iloc[-1] / clean.iloc[0]) ** (1 / (len(clean) - 1)) - 1)


def enrich_financial_trends(frame: pd.DataFrame) -> pd.DataFrame:
    """Add comparable margins, cash conversion and returns to annual facts."""
    if frame is None or frame.empty:
        return pd.DataFrame()
    data = frame.copy().sort_index()
    for column in (
        "revenue", "gross_profit", "operating_income", "net_income", "ocf",
        "capex", "assets", "equity", "debt", "shares", "receivables", "inventory",
    ):
        if column not in data:
            data[column] = np.nan
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data["fcf"] = data["ocf"] + data["capex"].fillna(0)
    data["gross_margin"] = data["gross_profit"] / data["revenue"]
    data["operating_margin"] = data["operating_income"] / data["revenue"]
    data["net_margin"] = data["net_income"] / data["revenue"]
    data["ocf_to_net_income"] = data["ocf"] / data["net_income"].replace(0, np.nan)
    data["fcf_to_net_income"] = data["fcf"] / data["net_income"].replace(0, np.nan)
    data["receivables_to_revenue"] = data["receivables"] / data["revenue"]
    data["inventory_to_revenue"] = data["inventory"] / data["revenue"]
    avg_equity = (data["equity"] + data["equity"].shift(1)) / 2
    data["roe"] = data["net_income"] / avg_equity.replace(0, np.nan)
    invested_capital = data["equity"] + data["debt"]
    data["roic_proxy"] = data["operating_income"] / invested_capital.replace(0, np.nan)
    return data


def price_statistics(history: pd.DataFrame) -> dict[str, Any]:
    if history is None or history.empty or "Close" not in history:
        return {"data_points": 0}
    close = pd.to_numeric(history["Close"], errors="coerce").dropna()
    if close.empty:
        return {"data_points": 0}
    returns = close.pct_change().dropna()
    daily_change = float(close.iloc[-1] / close.iloc[-2] - 1) if len(close) > 1 and close.iloc[-2] else None
    running_peak = close.cummax()
    drawdowns = close / running_peak - 1
    drawdown_end = drawdowns.idxmin() if not drawdowns.empty else None
    drawdown_start = close.loc[:drawdown_end].idxmax() if drawdown_end is not None else None
    return {
        "latest": float(close.iloc[-1]),
        "daily_change": daily_change,
        "period_return": float(close.iloc[-1] / close.iloc[0] - 1) if len(close) > 1 and close.iloc[0] else None,
        "annualized_volatility": float(returns.std() * np.sqrt(252)) if len(returns) > 1 else None,
        "maximum_drawdown": float(drawdowns.min()) if not drawdowns.empty else None,
        "period_high": float(close.max()),
        "period_low": float(close.min()),
        "drawdown_start": str(getattr(drawdown_start, "date", lambda: drawdown_start)()),
        "drawdown_end": str(getattr(drawdown_end, "date", lambda: drawdown_end)()),
        "data_points": int(len(close)),
        "price_start": str(getattr(close.index.min(), "date", lambda: close.index.min())()),
        "price_end": str(getattr(close.index.max(), "date", lambda: close.index.max())()),
    }


def _band(value: float | None, thresholds: tuple[float, float], points: tuple[int, int, int], *, higher_is_better: bool = True) -> int | None:
    if value is None:
        return None
    low, high = thresholds
    result = points[2] if value >= high else points[1] if value >= low else points[0]
    return result if higher_is_better else points[0] + points[1] + points[2] - result


def _complete_score(parts: list[int | None]) -> int | None:
    available = [value for value in parts if value is not None]
    if not available:
        return None
    return int(round(sum(available) / (len(available) * 25) * 100))


def build_scorecards(
    trends: pd.DataFrame,
    profile: Mapping[str, Any],
    price: Mapping[str, Any],
) -> tuple[ScoreCard, ...]:
    latest = trends.iloc[-1] if trends is not None and not trends.empty else pd.Series(dtype=float)
    revenue_growth = cagr(trends["revenue"]) if "revenue" in trends else None
    margin = safe_number(latest.get("net_margin"))
    roe = safe_number(latest.get("roe"))
    ocf_conversion = safe_number(latest.get("ocf_to_net_income"))
    debt_assets = safe_divide(latest.get("debt"), latest.get("assets"))
    volatility = safe_number(price.get("annualized_volatility"))
    drawdown = safe_number(price.get("maximum_drawdown"))
    trailing_pe = safe_number(profile.get("trailing_pe"))
    forward_pe = safe_number(profile.get("forward_pe"))

    cards = [
        ScoreCard(
            "business_quality",
            _complete_score([_band(margin, (0.05, 0.15), (8, 17, 25)), _band(roe, (0.08, 0.18), (8, 17, 25)), _band(ocf_conversion, (0.7, 1.0), (6, 17, 25))]),
            "screening",
            tuple(item for item in (f"Net margin {margin:.1%}" if margin is not None else None, f"ROE {roe:.1%}" if roe is not None else None, f"OCF / net income {ocf_conversion:.2f}x" if ocf_conversion is not None else None) if item),
            "Equal-weighted margin, ROE and cash-conversion bands; not a moat score.",
            tuple(name for name, value in (("net margin", margin), ("ROE", roe), ("cash conversion", ocf_conversion)) if value is None),
        ),
        ScoreCard(
            "growth_profitability",
            _complete_score([_band(revenue_growth, (0.0, 0.10), (6, 16, 25)), _band(margin, (0.03, 0.12), (7, 17, 25))]),
            "screening",
            tuple(item for item in (f"Revenue CAGR {revenue_growth:.1%}" if revenue_growth is not None else None, f"Latest net margin {margin:.1%}" if margin is not None else None) if item),
            "Equal-weighted revenue CAGR and latest profitability bands.",
            tuple(name for name, value in (("multi-year revenue", revenue_growth), ("net margin", margin)) if value is None),
        ),
        ScoreCard(
            "balance_cashflow",
            _complete_score([_band(debt_assets, (0.30, 0.60), (25, 16, 5), higher_is_better=True), _band(ocf_conversion, (0.7, 1.0), (6, 17, 25))]),
            "screening",
            tuple(item for item in (f"Debt / assets {debt_assets:.1%}" if debt_assets is not None else None, f"OCF / net income {ocf_conversion:.2f}x" if ocf_conversion is not None else None) if item),
            "Equal-weighted leverage and cash-conversion bands.",
            tuple(name for name, value in (("debt/assets", debt_assets), ("cash conversion", ocf_conversion)) if value is None),
        ),
        ScoreCard(
            "valuation_market_risk",
            _complete_score([_band(volatility, (0.25, 0.45), (25, 15, 5), higher_is_better=True), _band(abs(drawdown) if drawdown is not None else None, (0.20, 0.40), (25, 15, 5), higher_is_better=True), _band(trailing_pe, (15, 35), (22, 16, 7), higher_is_better=True)]),
            "risk_screen",
            tuple(item for item in (f"Volatility {volatility:.1%}" if volatility is not None else None, f"Max drawdown {drawdown:.1%}" if drawdown is not None else None, f"Trailing P/E {trailing_pe:.1f}x" if trailing_pe is not None else None, f"Forward P/E {forward_pe:.1f}x" if forward_pe is not None else None) if item),
            "Equal-weighted volatility, drawdown and valuation bands. Higher score means a more favorable screen, not lower loss probability.",
            tuple(name for name, value in (("volatility", volatility), ("drawdown", drawdown), ("P/E", trailing_pe)) if value is None),
        ),
    ]
    return tuple(cards)


def composite_risk(price: Mapping[str, Any], trends: pd.DataFrame) -> dict[str, Any]:
    """Separate market-price risk from balance-sheet risk."""
    latest = trends.iloc[-1] if trends is not None and not trends.empty else pd.Series(dtype=float)
    volatility = safe_number(price.get("annualized_volatility"))
    drawdown = abs(safe_number(price.get("maximum_drawdown")) or 0)
    debt_assets = safe_divide(latest.get("debt"), latest.get("assets"))
    conversion = safe_number(latest.get("ocf_to_net_income"))
    points = 20.0
    reasons: list[str] = []
    if volatility is None:
        points += 15
        reasons.append("volatility unavailable")
    elif volatility >= 0.45:
        points += 35
        reasons.append("high historical volatility")
    elif volatility >= 0.25:
        points += 20
        reasons.append("moderate historical volatility")
    if drawdown >= 0.40:
        points += 30
        reasons.append("deep historical drawdown")
    elif drawdown >= 0.20:
        points += 16
        reasons.append("meaningful historical drawdown")
    if debt_assets is not None and debt_assets > 0.60:
        points += 12
        reasons.append("high debt relative to assets")
    if conversion is not None and conversion < 0.70:
        points += 10
        reasons.append("weak earnings cash conversion")
    score = int(min(100, round(points)))
    label = "High" if score >= 65 else "Moderate" if score >= 40 else "Low"
    balance_label = "Unknown" if debt_assets is None else "High" if debt_assets > 0.60 else "Moderate" if debt_assets > 0.35 else "Low"
    market_label = "Unknown" if volatility is None else "High" if volatility >= 0.45 or drawdown >= 0.40 else "Moderate" if volatility >= 0.25 or drawdown >= 0.20 else "Low"
    return {"score": score, "label": label, "reasons": reasons, "balance_sheet_risk": balance_label, "market_price_risk": market_label}


def detect_contradictions(
    trends: pd.DataFrame,
    profile: Mapping[str, Any],
    price: Mapping[str, Any],
) -> list[dict[str, str]]:
    latest = trends.iloc[-1] if trends is not None and not trends.empty else pd.Series(dtype=float)
    observations: list[dict[str, str]] = []
    revenue_growth = cagr(trends["revenue"]) if "revenue" in trends else None
    margin = safe_number(latest.get("net_margin"))
    conversion = safe_number(latest.get("ocf_to_net_income"))
    volatility = safe_number(price.get("annualized_volatility"))
    drawdown = safe_number(price.get("maximum_drawdown"))
    trailing, forward = safe_number(profile.get("trailing_pe")), safe_number(profile.get("forward_pe"))
    if revenue_growth is not None and revenue_growth > 0.15 and margin is not None and margin < 0.06:
        observations.append({"fact": f"Revenue CAGR is {revenue_growth:.1%}, while net margin is {margin:.1%}.", "comparison": "Growth is strong but profit retained from each revenue unit is thin.", "possible_cause": "The available data cannot establish the cause; product mix, pricing or costs should be checked in filings.", "implication": "Future revenue growth needs to convert into margin and cash flow to improve earnings quality."})
    if conversion is not None and conversion < 0.70:
        observations.append({"fact": f"Operating cash flow equals {conversion:.2f}x net income in the same reported period.", "comparison": "Cash conversion is below the 0.70x screening threshold.", "possible_cause": "Working capital and non-cash accounting items are possible explanations, but require filing verification.", "implication": "Reported profit should not be read as fully cash-backed."})
    if volatility is not None and (volatility > 0.45 or (drawdown is not None and drawdown < -0.35)):
        observations.append({"fact": f"Annualized volatility is {volatility:.1%}" + (f" and maximum drawdown is {drawdown:.1%}." if drawdown is not None else "."), "comparison": "Market-price risk is elevated even if balance-sheet metrics appear sound.", "possible_cause": "Price data alone cannot establish the cause.", "implication": "A financial-health score must not be interpreted as a low-risk stock label."})
    if trailing and forward and forward < trailing * 0.75:
        observations.append({"fact": f"Trailing P/E is {trailing:.1f}x versus forward P/E {forward:.1f}x.", "comparison": "The lower forward multiple embeds a material earnings-improvement expectation.", "possible_cause": "Consensus forecasts imply higher future earnings; this is an expectation, not a realized result.", "implication": "Valuation depends on forecast delivery and should be compared with peers and history."})
    return observations


def data_quality_summary(
    profile: Mapping[str, Any],
    trends: pd.DataFrame,
    news: list[Mapping[str, Any]],
    price: Mapping[str, Any],
    sources: list[str],
) -> dict[str, Any]:
    required_profile = ("company_name", "exchange", "currency", "sector", "industry", "market_cap")
    missing_profile = [key for key in required_profile if profile.get(key) in (None, "", "N/A")]
    required_trend = ("revenue", "net_income", "ocf", "assets", "equity", "debt")
    missing_trend = [key for key in required_trend if trends.empty or key not in trends or trends[key].dropna().empty]
    latest_period = str(trends.index.max().date()) if not trends.empty and hasattr(trends.index.max(), "date") else None
    dates = [str(item.get("published_date")) for item in news if item.get("published_date")]
    missing_count = len(missing_profile) + len(missing_trend)
    completeness = max(0, round((len(required_profile) + len(required_trend) - missing_count) / (len(required_profile) + len(required_trend)) * 100))
    confidence = "High" if completeness >= 85 and price.get("data_points", 0) >= 250 else "Moderate" if completeness >= 55 else "Low"
    return {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": sorted(set(sources)),
        "missing_count": missing_count,
        "missing_fields": missing_profile + missing_trend,
        "latest_financial_period": latest_period,
        "news_period": f"{min(dates)} — {max(dates)}" if dates else None,
        "confidence": confidence,
        "completeness": completeness,
        "limitations": "Free providers may omit statement rows, revisions, estimates, article bodies or intraday data.",
    }


def peer_symbols(symbol: str, market: str) -> tuple[str, ...]:
    if symbol in PEER_SETS:
        return PEER_SETS[symbol]
    defaults = {
        "US": ("AAPL", "MSFT", "GOOGL", "AMZN"),
        "China A": ("600519.SS", "601138.SS", "600036.SS", "300750.SZ"),
        "Hong Kong": ("0700.HK", "9988.HK", "1810.HK", "3690.HK"),
        "Malaysia": ("1155.KL", "1023.KL", "1295.KL", "5347.KL"),
        "Singapore": ("D05.SI", "O39.SI", "U11.SI", "Z74.SI"),
    }
    return tuple(item for item in defaults.get(market, ()) if item != symbol)[:4]

