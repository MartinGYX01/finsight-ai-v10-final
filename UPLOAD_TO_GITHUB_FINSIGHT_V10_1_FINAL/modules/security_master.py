"""Unified security master and deterministic multilingual symbol search.

Search is deliberately local-first.  Remote provider lookup is used only when
the bundled master cannot produce a credible match; an optional AI fallback is
reserved for unresolved natural-language queries and its answer is validated
against a market-data search before it can become a canonical symbol.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
import csv
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from typing import Any, Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen


MASTER_PATH = Path(__file__).resolve().parents[1] / "data" / "security_master.csv"
MARKET_SUFFIX = {
    "US": "",
    "China A": ".SS",
    "Hong Kong": ".HK",
    "Malaysia": ".KL",
    "Singapore": ".SI",
}


@dataclass(frozen=True, slots=True)
class Security:
    canonical_id: str
    yahoo_symbol: str
    raw_symbol: str
    zh_name: str
    en_name: str
    exchange_zh: str
    exchange_en: str
    mic: str
    country: str
    market: str
    currency: str
    aliases: tuple[str, ...]
    search_tokens: str
    pinyin: str
    security_type: str
    data_source: str
    updated_at: str
    popularity: int = 0

    def display_name(self, language: str) -> str:
        if self.market == "China A" and language == "zh":
            return self.zh_name
        return self.en_name.strip() or self.zh_name

    def exchange_name(self, language: str) -> str:
        return self.exchange_zh if language == "zh" else self.exchange_en

    def display_label(self, language: str) -> str:
        symbol = self.raw_symbol if self.market == "China A" and language == "zh" else self.yahoo_symbol
        return f"{self.display_name(language)} · {symbol} · {self.exchange_name(language)}"

    def public_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["aliases"] = list(self.aliases)
        return payload


@dataclass(frozen=True, slots=True)
class SearchMatch:
    security: Security
    score: float
    reason: str


def _normalize(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).strip().casefold()
    return re.sub(r"[\s._\-/]+", "", text)


def _is_chinese(value: str) -> bool:
    return any("\u4e00" <= char <= "\u9fff" for char in value)


def load_security_master(path: Path = MASTER_PATH) -> tuple[Security, ...]:
    """Load the local search index once; callers may safely cache this tuple."""
    records: list[Security] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            records.append(
                Security(
                    canonical_id=row["canonical_id"].strip(),
                    yahoo_symbol=row["yahoo_symbol"].strip().upper(),
                    raw_symbol=row["raw_symbol"].strip().upper(),
                    zh_name=row["zh_name"].strip(),
                    en_name=row["en_name"].strip(),
                    exchange_zh=row["exchange_zh"].strip(),
                    exchange_en=row["exchange_en"].strip(),
                    mic=row["mic"].strip(),
                    country=row["country"].strip(),
                    market=row["market"].strip(),
                    currency=row["currency"].strip(),
                    aliases=tuple(a.strip() for a in row["aliases"].split("|") if a.strip()),
                    search_tokens=row["search_tokens"].strip(),
                    pinyin=row["pinyin"].strip(),
                    security_type=(
                        row["security_type"].strip()
                        if row["security_type"].strip() in {"common_stock", "etf", "adr"}
                        else "common_stock"
                    ),
                    data_source=row["data_source"].strip(),
                    updated_at=row["updated_at"].strip(),
                    popularity=int(row.get("popularity") or 0),
                )
            )
    return tuple(records)


SECURITIES = load_security_master()


def _candidate_strings(security: Security) -> tuple[str, ...]:
    return (
        security.yahoo_symbol,
        security.raw_symbol,
        security.zh_name,
        security.en_name,
        *security.aliases,
        security.search_tokens,
        security.pinyin,
    )


def _rank(security: Security, query: str, selected_market: str | None) -> SearchMatch | None:
    q = _normalize(query)
    if not q:
        return None
    candidates = [(raw, _normalize(raw)) for raw in _candidate_strings(security) if raw]
    exact_symbols = {_normalize(security.yahoo_symbol), _normalize(security.raw_symbol)}
    names = {_normalize(security.zh_name), _normalize(security.en_name)}
    aliases = {_normalize(value) for value in security.aliases}

    if q in exact_symbols:
        score, reason = 1000.0, "exact_symbol"
    elif q in names:
        score, reason = 950.0, "exact_name"
    elif q in aliases:
        score, reason = 925.0, "exact_alias"
    elif any(value.startswith(q) for value in exact_symbols):
        score, reason = 880.0, "symbol_prefix"
    elif any(value.startswith(q) for value in names | aliases):
        score, reason = 820.0, "name_prefix"
    elif any(q in value for _, value in candidates):
        score, reason = 740.0, "token_or_pinyin"
    else:
        similarity = max((SequenceMatcher(None, q, value).ratio() for _, value in candidates), default=0.0)
        if len(q) < 3 or similarity < 0.62:
            return None
        score, reason = 520.0 + similarity * 150.0, "fuzzy"

    if selected_market and selected_market != "All" and security.market == selected_market:
        score += 24.0
    score += min(security.popularity, 100) / 10.0
    return SearchMatch(security=security, score=score, reason=reason)


def search_local(
    query: str,
    *,
    selected_market: str | None = None,
    limit: int = 8,
    universe: Iterable[Security] = SECURITIES,
) -> list[SearchMatch]:
    """Return ranked local candidates in well below the 300 ms target."""
    matches = [match for item in universe if (match := _rank(item, query, selected_market))]
    return sorted(matches, key=lambda item: (-item.score, -item.security.popularity, item.security.yahoo_symbol))[:limit]


def infer_numeric_symbol(query: str, selected_market: str | None = None) -> tuple[str, str] | None:
    cleaned = re.sub(r"\D", "", query)
    if not cleaned or cleaned != query.strip():
        return None
    if len(cleaned) == 6 and (selected_market in (None, "All", "China A")):
        suffix = ".SS" if cleaned.startswith(("5", "6", "9")) else ".BJ" if cleaned.startswith(("4", "8")) else ".SZ"
        return f"{cleaned}{suffix}", "China A"
    if len(cleaned) <= 5 and selected_market in {"Hong Kong", "Malaysia"}:
        suffix = MARKET_SUFFIX[selected_market]
        padded = cleaned.zfill(4) if selected_market == "Hong Kong" else cleaned
        return f"{padded}{suffix}", selected_market
    return None


def _provider_search(query: str, limit: int = 8) -> list[Security]:
    """Search Yahoo's public symbol lookup and normalize supported equities."""
    params = {"q": query, "quotesCount": str(limit), "newsCount": "0", "enableFuzzyQuery": "true"}
    request = Request(
        "https://query1.finance.yahoo.com/v1/finance/search?" + urlencode(params),
        headers={"User-Agent": "Mozilla/5.0 FinSight-AI/10.0", "Accept": "application/json"},
    )
    payload: dict[str, Any] = {}
    for attempt in range(2):
        try:
            with urlopen(request, timeout=4.0) as response:
                payload = json.loads(response.read().decode("utf-8", errors="replace"))
            break
        except Exception:
            if attempt == 0:
                time.sleep(0.2)
    if not payload:
        return []

    results: list[Security] = []
    for quote in payload.get("quotes") or []:
        symbol = str(quote.get("symbol") or "").upper()
        quote_type = str(quote.get("quoteType") or "").upper()
        if not symbol or quote_type not in {"EQUITY", "ETF"}:
            continue
        market = market_from_symbol(symbol)
        name = str(quote.get("longname") or quote.get("shortname") or symbol).strip()
        exchange = str(quote.get("exchDisp") or quote.get("exchange") or "Exchange unavailable")
        results.append(
            Security(
                canonical_id=f"REMOTE-{symbol}", yahoo_symbol=symbol,
                raw_symbol=symbol.split(".", 1)[0], zh_name=name, en_name=name,
                exchange_zh=exchange, exchange_en=exchange, mic="",
                country="", market=market, currency="", aliases=(),
                search_tokens=name, pinyin="", security_type=quote_type.lower(),
                data_source="Yahoo Finance search", updated_at="live", popularity=0,
            )
        )
    return results


def market_from_symbol(symbol: str) -> str:
    upper = symbol.upper()
    if upper.endswith((".SS", ".SZ", ".BJ", ".SH")):
        return "China A"
    if upper.endswith(".HK"):
        return "Hong Kong"
    if upper.endswith(".KL"):
        return "Malaysia"
    if upper.endswith(".SI"):
        return "Singapore"
    return "US"


def _semantic_fallback(query: str, selected_market: str) -> Security | None:
    """Use the configured model only after deterministic search has failed.

    A model answer never becomes a security directly.  The proposed provider
    symbol must match either the local master or a public provider result.
    """
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or len(query) > 120:
        return None
    try:
        from openai import OpenAI

        response = OpenAI(api_key=api_key).responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-5.5"),
            instructions=(
                "Resolve a natural-language company query to one likely public equity "
                "ticker. Return only JSON with keys symbol and reason. Prefer the "
                f"selected market {selected_market}. Do not invent a ticker."
            ),
            input=query,
        )
        raw = response.output_text.strip().removeprefix("```json").removesuffix("```").strip()
        symbol = str(json.loads(raw).get("symbol") or "").upper()
    except Exception:
        return None
    if not re.fullmatch(r"[A-Z0-9-]{1,12}(?:\.(?:SS|SZ|BJ|HK|KL|SI))?", symbol):
        return None
    local = search_local(symbol, selected_market=selected_market, limit=1)
    if local and local[0].score >= 900:
        return local[0].security
    return next((item for item in _provider_search(symbol, limit=5) if item.yahoo_symbol == symbol), None)


def resolve_security(query: str, selected_market: str = "All", *, allow_remote: bool = True) -> Security | None:
    """Resolve aliases, names, partial codes and provider symbols to one ID."""
    cleaned = str(query or "").strip()
    if not cleaned:
        return None
    local = search_local(cleaned, selected_market=selected_market, limit=1)
    if local and local[0].score >= 700:
        return local[0].security

    inferred = infer_numeric_symbol(cleaned, selected_market)
    if inferred:
        symbol, market = inferred
        existing = search_local(symbol, selected_market=market, limit=1)
        if existing and existing[0].score >= 900:
            return existing[0].security
        return Security(
            canonical_id=f"INFERRED-{symbol}", yahoo_symbol=symbol,
            raw_symbol=symbol.split(".", 1)[0], zh_name=symbol, en_name=symbol,
            exchange_zh="待数据源确认", exchange_en="Provider-resolved exchange",
            mic="", country="China" if market == "China A" else "", market=market,
            currency="CNY" if market == "China A" else "", aliases=(), search_tokens="",
            pinyin="", security_type="common_stock", data_source="inferred rule",
            updated_at="live", popularity=0,
        )

    upper = cleaned.upper()
    if re.fullmatch(r"[A-Z0-9-]{1,12}(?:\.(?:SS|SZ|BJ|HK|KL|SI))?", upper):
        remote = _provider_search(upper, limit=3) if allow_remote else []
        exact = next((item for item in remote if item.yahoo_symbol == upper), None)
        if exact:
            return exact

    if allow_remote:
        if selected_market == "China A" or _is_chinese(cleaned):
            try:
                from modules.china_data import search_china_symbols

                china_matches = search_china_symbols(cleaned, limit=8)
            except Exception:
                china_matches = []
            if china_matches:
                zh_name, symbol = china_matches[0]
                provider = next((item for item in _provider_search(symbol, limit=5) if item.yahoo_symbol == symbol), None)
                exchange_zh = "上海证券交易所" if symbol.endswith(".SS") else "北京证券交易所" if symbol.endswith(".BJ") else "深圳证券交易所"
                exchange_en = "Shanghai Stock Exchange" if symbol.endswith(".SS") else "Beijing Stock Exchange" if symbol.endswith(".BJ") else "Shenzhen Stock Exchange"
                return Security(
                    canonical_id=f"CN-LIVE-{symbol}", yahoo_symbol=symbol,
                    raw_symbol=symbol.split(".", 1)[0], zh_name=zh_name,
                    en_name=(provider.en_name if provider else symbol),
                    exchange_zh=exchange_zh, exchange_en=exchange_en,
                    mic="XSHG" if symbol.endswith(".SS") else "XBSE" if symbol.endswith(".BJ") else "XSHE",
                    country="China", market="China A", currency="CNY", aliases=(),
                    search_tokens=zh_name, pinyin="", security_type="common_stock",
                    data_source="Eastmoney search + Yahoo validation" if provider else "Eastmoney search",
                    updated_at="live", popularity=0,
                )
        remote = _provider_search(cleaned)
        if remote:
            preferred = [item for item in remote if selected_market in ("All", item.market)]
            return (preferred or remote)[0]
        semantic = _semantic_fallback(cleaned, selected_market)
        if semantic:
            return semantic
    return local[0].security if local else None


def search_options(language: str, selected_market: str = "All") -> list[Security]:
    records = [item for item in SECURITIES if selected_market == "All" or item.market == selected_market]
    return sorted(records, key=lambda item: (-item.popularity, item.display_name(language)))
