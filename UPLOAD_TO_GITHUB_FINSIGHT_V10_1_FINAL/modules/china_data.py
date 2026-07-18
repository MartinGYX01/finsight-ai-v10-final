"""Extra China A-share discovery and price-data channels.

Yahoo remains FinSight's default provider. This module is only used for
mainland listings when Yahoo search or history is incomplete. It deliberately
returns the same dictionaries/dataframes as the existing data layer, so the AI
report is still generated once from one normalized payload.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
import os
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd


CHINA_SUFFIXES = (".SS", ".SZ", ".BJ", ".SH")


def is_china_a_symbol(symbol: str) -> bool:
    return str(symbol).upper().endswith(CHINA_SUFFIXES)


def china_code(symbol: str) -> str:
    return str(symbol).upper().split(".", 1)[0].zfill(6)


def yahoo_symbol(symbol: str) -> str:
    """Translate Tushare's Shanghai suffix to Yahoo's suffix."""
    upper = str(symbol).upper()
    return upper[:-3] + ".SS" if upper.endswith(".SH") else upper


def tushare_symbol(symbol: str) -> str:
    upper = str(symbol).upper()
    return upper[:-3] + ".SH" if upper.endswith(".SS") else upper


def _eastmoney_secid(symbol: str) -> str:
    code = china_code(symbol)
    return f"1.{code}" if code.startswith(("5", "6", "9")) else f"0.{code}"


def _json_request(
    url: str,
    *,
    payload: dict[str, Any] | None = None,
    timeout: float = 5.0,
) -> Any:
    body = None
    headers = {
        "User-Agent": "Mozilla/5.0 FinSight-AI/9.0",
        "Accept": "application/json,text/plain,*/*",
    }
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=headers)
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8", errors="replace"))
        except Exception as error:
            last_error = error
            if attempt < 2:
                time.sleep(0.25 * (2**attempt))
    assert last_error is not None
    raise last_error


def _period_start(period: str) -> datetime:
    years = {"1y": 1, "2y": 2, "5y": 5, "10y": 10, "max": 25}.get(period, 5)
    return datetime.now() - timedelta(days=years * 366)


def _normalize_history(
    frame: pd.DataFrame,
    *,
    date_column: str,
    volume_column: str,
) -> pd.DataFrame:
    if frame.empty:
        return frame
    normalized = pd.DataFrame(index=pd.to_datetime(frame[date_column], errors="coerce"))
    for source, target in (
        ("open", "Open"),
        ("high", "High"),
        ("low", "Low"),
        ("close", "Close"),
        (volume_column, "Volume"),
    ):
        normalized[target] = pd.to_numeric(frame[source].to_numpy(), errors="coerce")
    return normalized[~normalized.index.isna()].sort_index().dropna(subset=["Close"])


def _history_from_tushare(symbol: str, period: str) -> pd.DataFrame:
    """Use an optional Tushare token without adding another SDK dependency."""
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if not token:
        return pd.DataFrame()
    response = _json_request(
        "https://api.tushare.pro",
        payload={
            "api_name": "daily",
            "token": token,
            "params": {
                "ts_code": tushare_symbol(symbol),
                "start_date": _period_start(period).strftime("%Y%m%d"),
                "end_date": datetime.now().strftime("%Y%m%d"),
            },
            "fields": "trade_date,open,high,low,close,vol,amount",
        },
    )
    data = response.get("data") or {}
    fields = data.get("fields") or []
    items = data.get("items") or []
    if not fields or not items:
        return pd.DataFrame()
    frame = pd.DataFrame(items, columns=fields)
    return _normalize_history(frame, date_column="trade_date", volume_column="vol")


def _history_from_eastmoney(symbol: str, period: str) -> pd.DataFrame:
    params = {
        "secid": _eastmoney_secid(symbol),
        "klt": "101",
        "fqt": "1",
        "beg": _period_start(period).strftime("%Y%m%d"),
        "end": "20500101",
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
    }
    response = _json_request(
        "https://push2his.eastmoney.com/api/qt/stock/kline/get?" + urlencode(params)
    )
    klines = ((response or {}).get("data") or {}).get("klines") or []
    rows = [str(item).split(",") for item in klines]
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(
        rows,
        columns=[
            "date", "open", "close", "high", "low", "volume", "amount",
            "amplitude", "change_pct", "change", "turnover",
        ],
    )
    return _normalize_history(frame, date_column="date", volume_column="volume")


def fetch_china_history(symbol: str, period: str = "5y") -> pd.DataFrame:
    """Try configured Tushare first, then a no-key Eastmoney price fallback."""
    for loader in (_history_from_tushare, _history_from_eastmoney):
        try:
            history = loader(symbol, period)
        except Exception:
            history = pd.DataFrame()
        if not history.empty:
            history.attrs["data_provider"] = (
                "Tushare" if loader is _history_from_tushare else "Eastmoney fallback"
            )
            return history
    return pd.DataFrame()


def fetch_china_profile(symbol: str) -> dict[str, Any]:
    """Return a minimal normalized profile from Eastmoney's quote endpoint."""
    params = {
        "secid": _eastmoney_secid(symbol),
        "fields": "f57,f58,f84,f116,f117,f127,f152",
    }
    response = _json_request(
        "https://push2.eastmoney.com/api/qt/stock/get?" + urlencode(params)
    )
    data = (response or {}).get("data") or {}
    name = data.get("f58")
    if not name:
        return {}
    upper = yahoo_symbol(symbol)
    exchange = (
        "SSE" if upper.endswith(".SS") else "BSE" if upper.endswith(".BJ") else "SZSE"
    )
    return {
        "company_name": str(name),
        "sector": data.get("f127") or "中国 A 股",
        "industry": data.get("f127") or "暂无行业数据",
        "country": "China",
        "currency": "CNY",
        "financial_currency": "CNY",
        "market_cap": data.get("f116") if isinstance(data.get("f116"), (int, float)) else None,
        "business_summary": "备用行情渠道仅提供基础公司资料；完整公司描述应以公司公开披露文件为准。",
        "website": None,
        "exchange": exchange,
        "beta": None,
        "trailing_pe": None,
        "forward_pe": None,
        "dividend_yield": None,
        "data_provider": "Eastmoney fallback",
        "data_updated_at": datetime.now().isoformat(timespec="seconds"),
    }


def _tushare_query(api_name: str, symbol: str, fields: str) -> list[dict[str, Any]]:
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if not token:
        return []
    response = _json_request(
        "https://api.tushare.pro",
        payload={
            "api_name": api_name,
            "token": token,
            "params": {"ts_code": tushare_symbol(symbol)},
            "fields": fields,
        },
        timeout=7.0,
    )
    data = response.get("data") or {}
    names = data.get("fields") or []
    rows = data.get("items") or []
    return [dict(zip(names, row)) for row in rows]


def _latest_annual(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Prefer audited year-end rows, then fall back to the latest disclosure."""
    unique: dict[str, dict[str, Any]] = {}
    for row in rows:
        end_date = str(row.get("end_date") or "")
        if end_date and end_date not in unique:
            unique[end_date] = row
    ordered = [unique[key] for key in sorted(unique, reverse=True)]
    annual = [row for row in ordered if str(row.get("end_date", "")).endswith("1231")]
    return annual or ordered


def _as_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def fetch_china_financials(symbol: str) -> dict[str, float | None]:
    """Use optional Tushare statements to fill A-share fundamentals."""
    if not os.getenv("TUSHARE_TOKEN", "").strip():
        return {}
    try:
        income = _latest_annual(
            _tushare_query("income", symbol, "end_date,revenue,n_income")
        )
        balance = _latest_annual(
            _tushare_query(
                "balancesheet",
                symbol,
                "end_date,total_assets,total_hldr_eqy_exc_min_int,total_cur_assets,"
                "total_cur_liab,st_borr,lt_borr,bond_payable,non_cur_liab_due_1y",
            )
        )
        cash = _latest_annual(
            _tushare_query("cashflow", symbol, "end_date,n_cashflow_act")
        )
    except Exception:
        return {}

    latest_income = income[0] if income else {}
    previous_income = income[1] if len(income) > 1 else {}
    latest_balance = balance[0] if balance else {}
    debt_parts = [
        _as_float(latest_balance.get(key))
        for key in ("st_borr", "lt_borr", "bond_payable", "non_cur_liab_due_1y")
    ]
    debt_values = [value for value in debt_parts if value is not None]
    return {
        "revenue": _as_float(latest_income.get("revenue")),
        "previous_revenue": _as_float(previous_income.get("revenue")),
        "net_income": _as_float(latest_income.get("n_income")),
        "total_assets": _as_float(latest_balance.get("total_assets")),
        "stockholders_equity": _as_float(
            latest_balance.get("total_hldr_eqy_exc_min_int")
        ),
        "current_assets": _as_float(latest_balance.get("total_cur_assets")),
        "current_liabilities": _as_float(latest_balance.get("total_cur_liab")),
        "total_debt": sum(debt_values) if debt_values else None,
        "operating_cash_flow": _as_float(
            (cash[0] if cash else {}).get("n_cashflow_act")
        ),
    }
def search_china_symbols(query: str, limit: int = 8) -> list[tuple[str, str]]:
    """Search the full A-share name universe through Eastmoney suggestions."""
    cleaned = " ".join(str(query).strip().split())
    if not cleaned:
        return []
    url = (
        "https://searchapi.eastmoney.com/api/suggest/get?"
        + urlencode(
            {
                "input": cleaned,
                "type": "14",
                "count": str(max(1, min(limit, 20))),
                "token": "D43BF722C8E33BDC906FB84D85E326E8",
            }
        )
    )
    try:
        response = _json_request(url)
    except Exception:
        return []
    quotedata = ((response or {}).get("QuotationCodeTable") or {}).get("Data") or []
    results: list[tuple[str, str]] = []
    for item in quotedata:
        code = str(item.get("Code") or "").strip()
        name = str(item.get("Name") or "").strip()
        market = str(item.get("MktNum") or "")
        if len(code) != 6 or not code.isdigit() or not name:
            continue
        if market == "1" or code.startswith(("5", "6", "9")):
            symbol = f"{code}.SS"
        elif code.startswith(("4", "8")):
            symbol = f"{code}.BJ"
        else:
            symbol = f"{code}.SZ"
        results.append((name, symbol))
        if len(results) >= limit:
            break
    return results
