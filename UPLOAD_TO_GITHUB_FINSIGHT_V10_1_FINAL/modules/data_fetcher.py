"""Cloud-safe market-data adapters with graceful provider degradation.

The module deliberately uses Python's standard HTTP client instead of
yfinance/curl_cffi.  This keeps Streamlit Community Cloud startup free from
native networking crashes. Provider failures become ordinary Python
exceptions that the report pipeline can display as friendly messages.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

import pandas as pd

from modules.china_data import (
    fetch_china_financials,
    fetch_china_history,
    fetch_china_profile,
    is_china_a_symbol,
)


class StockDataError(Exception):
    """A friendly data error that is safe to show in the Streamlit app."""


_PERIODS = {"1mo", "3mo", "6mo", "1y", "2y", "3y", "5y", "10y", "max"}


def _request_json(url: str, timeout: float = 8.0) -> dict[str, Any]:
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; FinSightAI/10.1; +https://streamlit.io)",
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "en-US,en;q=0.8",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        raise StockDataError("The market-data provider is temporarily unavailable.") from error
    if not isinstance(payload, dict):
        raise StockDataError("The market-data provider returned an invalid response.")
    return payload


def _chart_result(ticker_symbol: str, period: str) -> dict[str, Any]:
    selected_period = period if period in _PERIODS else "5y"
    encoded = quote(ticker_symbol.strip().upper(), safe="")
    params = urlencode(
        {
            "range": selected_period,
            "interval": "1d",
            "includePrePost": "false",
            "events": "div,splits",
        }
    )
    payload = _request_json(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?{params}"
    )
    chart = payload.get("chart") if isinstance(payload.get("chart"), dict) else {}
    error = chart.get("error")
    results = chart.get("result") if isinstance(chart.get("result"), list) else []
    if error or not results or not isinstance(results[0], dict):
        raise StockDataError(f"No market data was found for '{ticker_symbol}'.")
    return results[0]


def _history_from_chart(result: dict[str, Any]) -> pd.DataFrame:
    timestamps = result.get("timestamp") if isinstance(result.get("timestamp"), list) else []
    indicators = result.get("indicators") if isinstance(result.get("indicators"), dict) else {}
    quotes = indicators.get("quote") if isinstance(indicators.get("quote"), list) else []
    quote_data = quotes[0] if quotes and isinstance(quotes[0], dict) else {}
    adjusted = indicators.get("adjclose") if isinstance(indicators.get("adjclose"), list) else []
    adjusted_data = adjusted[0] if adjusted and isinstance(adjusted[0], dict) else {}
    adjusted_close = adjusted_data.get("adjclose") if isinstance(adjusted_data.get("adjclose"), list) else []

    if not timestamps:
        return pd.DataFrame()

    def values(name: str) -> list[Any]:
        raw = quote_data.get(name)
        return raw if isinstance(raw, list) else []

    rows: list[dict[str, Any]] = []
    for index, stamp in enumerate(timestamps):
        try:
            date = pd.to_datetime(int(stamp), unit="s", utc=True).tz_convert(None)
        except (TypeError, ValueError, OverflowError):
            continue
        raw_close = adjusted_close[index] if index < len(adjusted_close) else None
        if raw_close is None:
            close_values = values("close")
            raw_close = close_values[index] if index < len(close_values) else None
        if raw_close is None:
            continue
        row: dict[str, Any] = {"Date": date, "Close": raw_close}
        for source, target in (("open", "Open"), ("high", "High"), ("low", "Low"), ("volume", "Volume")):
            series = values(source)
            row[target] = series[index] if index < len(series) else None
        rows.append(row)

    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows).set_index("Date").sort_index()
    for column in ("Open", "High", "Low", "Close", "Volume"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=["Close"])
    frame.attrs["data_provider"] = "Yahoo Finance chart API"
    return frame


def fetch_stock_history(ticker_symbol: str, period: str = "5y") -> pd.DataFrame:
    """Fetch one symbol; China A shares use the dedicated fallback first."""
    history = pd.DataFrame()
    if is_china_a_symbol(ticker_symbol):
        try:
            history = fetch_china_history(ticker_symbol, period)
        except Exception:
            history = pd.DataFrame()
    if history.empty:
        try:
            history = _history_from_chart(_chart_result(ticker_symbol, period))
        except StockDataError:
            history = pd.DataFrame()
    if history.empty or "Close" not in history.columns:
        raise StockDataError(
            f"Price data for '{ticker_symbol}' is temporarily unavailable. Please try again later."
        )
    return history


def fetch_company_profile(ticker_symbol: str) -> dict[str, Any]:
    """Fetch a compact company identity without loading native providers."""
    if is_china_a_symbol(ticker_symbol):
        try:
            profile = fetch_china_profile(ticker_symbol)
        except Exception:
            profile = {}
        if profile:
            return profile

    params = urlencode(
        {
            "q": ticker_symbol,
            "quotesCount": 5,
            "newsCount": 0,
            "enableFuzzyQuery": "false",
        }
    )
    payload = _request_json(f"https://query1.finance.yahoo.com/v1/finance/search?{params}")
    quotes = payload.get("quotes") if isinstance(payload.get("quotes"), list) else []
    wanted = ticker_symbol.strip().upper()
    match = next(
        (
            item
            for item in quotes
            if isinstance(item, dict) and str(item.get("symbol", "")).upper() == wanted
        ),
        None,
    )
    if not isinstance(match, dict):
        raise StockDataError(f"No company profile was found for '{ticker_symbol}'.")
    return {
        "company_name": match.get("longname") or match.get("shortname") or wanted,
        "sector": match.get("sector") or "N/A",
        "industry": match.get("industry") or "N/A",
        "country": match.get("country") or "N/A",
        "currency": match.get("currency"),
        "financial_currency": None,
        "market_cap": None,
        "business_summary": "Company description is unavailable from the current public endpoint.",
        "website": None,
        "exchange": match.get("exchange"),
        "exchange_name": match.get("exchDisp") or match.get("exchange"),
        "beta": None,
        "trailing_pe": None,
        "forward_pe": None,
        "price_to_book": None,
        "price_to_sales": None,
        "enterprise_to_ebitda": None,
        "shares_outstanding": None,
        "fifty_two_week_high": None,
        "fifty_two_week_low": None,
        "dividend_yield": None,
        "data_provider": "Yahoo Finance search API",
        "data_updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def fetch_financial_data(ticker_symbol: str) -> dict[str, float | None]:
    """Return verified latest fields when available; never invent missing data."""
    fields = {
        "revenue": None,
        "previous_revenue": None,
        "net_income": None,
        "total_assets": None,
        "stockholders_equity": None,
        "current_assets": None,
        "current_liabilities": None,
        "total_debt": None,
        "operating_cash_flow": None,
    }
    if is_china_a_symbol(ticker_symbol):
        try:
            china_values = fetch_china_financials(ticker_symbol)
        except Exception:
            china_values = {}
        if china_values:
            fields.update({key: china_values.get(key) for key in fields})
    return fields


def fetch_annual_financial_history(ticker_symbol: str) -> pd.DataFrame:
    """Annual statements are omitted when no authenticated source is configured."""
    return pd.DataFrame()


def _published_date(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).strftime("%d %b %Y")
        parsed = pd.to_datetime(value, utc=True, errors="coerce")
        return None if pd.isna(parsed) else parsed.strftime("%d %b %Y")
    except (TypeError, ValueError, OverflowError):
        return None


def fetch_company_news(ticker_symbol: str, limit: int = 8) -> list[dict[str, str | None]]:
    params = urlencode({"q": ticker_symbol, "quotesCount": 0, "newsCount": max(1, min(limit, 10))})
    try:
        payload = _request_json(f"https://query1.finance.yahoo.com/v1/finance/search?{params}")
    except StockDataError:
        return []
    raw_news = payload.get("news") if isinstance(payload.get("news"), list) else []
    articles: list[dict[str, str | None]] = []
    seen: set[str] = set()
    for item in raw_news:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        title = str(item["title"])
        fingerprint = " ".join(title.casefold().split())
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        articles.append(
            {
                "title": title,
                "publisher": str(item.get("publisher") or "Publisher unavailable"),
                "published_date": _published_date(item.get("providerPublishTime")),
                "link": str(item.get("link")) if item.get("link") else None,
                "category": _news_category(title),
                "analysis_scope": "headline_only",
            }
        )
        if len(articles) >= limit:
            break
    return articles


def _news_category(title: str) -> str:
    lowered = title.casefold()
    categories = (
        ("earnings", ("earnings", "revenue", "profit", "guidance", "results", "财报", "业绩")),
        ("regulation", ("regulator", "regulatory", "probe", "fine", "监管", "调查")),
        ("m_and_a", ("acquire", "merger", "takeover", "收购", "并购")),
        ("operations", ("launch", "order", "contract", "factory", "业务", "订单", "产品")),
        ("industry", ("industry", "sector", "market", "行业", "市场")),
    )
    return next(
        (category for category, words in categories if any(word in lowered for word in words)),
        "company",
    )
