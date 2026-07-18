"""Live homepage market intelligence and privacy-conscious region detection."""

from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import math
import os
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd

from modules.data_fetcher import StockDataError, fetch_stock_history
from modules.security_master import market_from_symbol, resolve_security


VALID_MARKETS = {"US", "China A", "Hong Kong", "Malaysia", "Singapore"}


def normalize_market(market: str | None) -> str:
    return str(market) if str(market) in VALID_MARKETS else "US"


@dataclass(frozen=True)
class StockSnapshot:
    symbol: str
    name_en: str
    name_zh: str
    market: str
    price: float | None
    day_change: float | None
    week_change: float | None
    volume_ratio: float | None
    volatility: float | None
    activity_score: float
    anomaly_score: float


@dataclass(frozen=True)
class BenchmarkSnapshot:
    symbol: str
    name_en: str
    name_zh: str
    change: float | None


@dataclass(frozen=True)
class MarketBrief:
    market: str
    popular: tuple[StockSnapshot, ...]
    unusual: tuple[StockSnapshot, ...]
    benchmarks: tuple[BenchmarkSnapshot, ...]
    focus: StockSnapshot | None
    live: bool


@dataclass(frozen=True)
class RegionPreference:
    market: str
    country_code: str | None
    source: str


MARKET_UNIVERSES: dict[str, tuple[tuple[str, str, str], ...]] = {
    "US": (
        ("NVDA", "Nvidia", "英伟达"),
        ("AAPL", "Apple", "苹果"),
        ("MSFT", "Microsoft", "微软"),
        ("TSLA", "Tesla", "特斯拉"),
        ("AMZN", "Amazon", "亚马逊"),
        ("META", "Meta", "Meta"),
        ("GOOGL", "Alphabet", "谷歌"),
        ("AVGO", "Broadcom", "博通"),
    ),
    "China A": (
        ("600519.SS", "Kweichow Moutai", "贵州茅台"),
        ("000001.SZ", "Ping An Bank", "平安银行"),
        ("300750.SZ", "CATL", "宁德时代"),
        ("002594.SZ", "BYD", "比亚迪"),
        ("600036.SS", "China Merchants Bank", "招商银行"),
        ("601318.SS", "Ping An Insurance", "中国平安"),
        ("300059.SZ", "East Money Information", "东方财富"),
        ("688981.SS", "SMIC", "中芯国际"),
        ("601899.SS", "Zijin Mining", "紫金矿业"),
        ("000858.SZ", "Wuliangye", "五粮液"),
        ("600900.SS", "China Yangtze Power", "长江电力"),
        ("601012.SS", "LONGi Green Energy", "隆基绿能"),
    ),
    "Hong Kong": (
        ("0700.HK", "Tencent", "腾讯"),
        ("9988.HK", "Alibaba", "阿里巴巴"),
        ("1810.HK", "Xiaomi", "小米"),
        ("3690.HK", "Meituan", "美团"),
        ("1211.HK", "BYD", "比亚迪股份"),
        ("0941.HK", "China Mobile", "中国移动"),
    ),
    "Malaysia": (
        ("1155.KL", "Maybank", "马来亚银行"),
        ("1023.KL", "CIMB", "联昌国际"),
        ("1295.KL", "Public Bank", "大众银行"),
        ("5347.KL", "Tenaga", "国家能源"),
        ("5183.KL", "Petronas Chemicals", "国油化学"),
        ("5681.KL", "Petronas Dagangan", "国油贸易"),
    ),
    "Singapore": (
        ("D05.SI", "DBS", "星展银行"),
        ("O39.SI", "OCBC", "华侨银行"),
        ("U11.SI", "UOB", "大华银行"),
        ("Z74.SI", "Singtel", "新加坡电信"),
        ("C6L.SI", "Singapore Airlines", "新加坡航空"),
        ("S68.SI", "SGX", "新交所"),
    ),
}


BENCHMARKS: tuple[tuple[str, str, str], ...] = (
    ("^GSPC", "S&P 500", "标普 500"),
    ("000001.SS", "SSE Composite", "上证指数"),
    ("^HSI", "Hang Seng", "恒生指数"),
    ("^KLSE", "FTSE Bursa KLCI", "马来西亚综指"),
    ("^STI", "Straits Times", "海峡时报指数"),
)


COUNTRY_TO_MARKET = {
    "US": "US",
    "CN": "China A",
    "HK": "Hong Kong",
    "MY": "Malaysia",
    "SG": "Singapore",
}


TIMEZONE_TO_MARKET = {
    "Asia/Kuala_Lumpur": "Malaysia",
    "Asia/Kuching": "Malaysia",
    "Asia/Singapore": "Singapore",
    "Asia/Hong_Kong": "Hong Kong",
    "Asia/Shanghai": "China A",
    "Asia/Chongqing": "China A",
    "Asia/Urumqi": "China A",
}


def _country_from_locale(locale: str | None) -> str | None:
    if not locale:
        return None
    match = re.search(r"[-_]([A-Za-z]{2})(?:$|[-_])", locale)
    return match.group(1).upper() if match else None


def _public_ip_country(ip_address: str | None) -> str | None:
    """Resolve a public IP once without retaining the address in app state."""
    if not ip_address:
        return None
    try:
        parsed = ipaddress.ip_address(ip_address.strip())
    except ValueError:
        return None
    if not parsed.is_global:
        return None

    request = Request(
        f"https://ipapi.co/{quote(str(parsed), safe='')}/country/",
        headers={"User-Agent": "FinSight-AI/8.0"},
    )
    try:
        with urlopen(request, timeout=1.5) as response:
            country = response.read(8).decode("utf-8", errors="ignore").strip().upper()
    except Exception:
        return None
    return country if re.fullmatch(r"[A-Z]{2}", country) else None


def detect_preferred_market(
    timezone: str | None,
    locale: str | None,
    ip_address: str | None = None,
) -> RegionPreference:
    """Infer a useful home market with graceful, privacy-conscious fallbacks."""
    if timezone in TIMEZONE_TO_MARKET:
        return RegionPreference(TIMEZONE_TO_MARKET[timezone], None, "timezone")

    locale_country = _country_from_locale(locale)
    if locale_country in COUNTRY_TO_MARKET:
        return RegionPreference(
            COUNTRY_TO_MARKET[locale_country], locale_country, "locale"
        )

    # Timezone and browser locale are sufficient for the default experience.
    # External IP geolocation is opt-in so the app performs no network I/O
    # during Streamlit's startup health check.
    ip_country = (
        _public_ip_country(ip_address)
        if os.getenv("FINSIGHT_ENABLE_IP_LOOKUP", "0") == "1"
        else None
    )
    if ip_country in COUNTRY_TO_MARKET:
        return RegionPreference(COUNTRY_TO_MARKET[ip_country], ip_country, "ip")

    if timezone and timezone.startswith("America/"):
        return RegionPreference("US", None, "timezone")
    return RegionPreference("US", locale_country or ip_country, "fallback")


def _ticker_frame(downloaded: pd.DataFrame, symbol: str) -> pd.DataFrame:
    if downloaded.empty:
        return pd.DataFrame()
    if isinstance(downloaded.columns, pd.MultiIndex):
        level_zero = downloaded.columns.get_level_values(0)
        level_one = downloaded.columns.get_level_values(1)
        if symbol in level_zero:
            return downloaded[symbol].copy()
        if symbol in level_one:
            return downloaded.xs(symbol, axis=1, level=1).copy()
        return pd.DataFrame()
    return downloaded.copy()


def _percentage_change(latest: float, earlier: float) -> float | None:
    if not math.isfinite(latest) or not math.isfinite(earlier) or earlier == 0:
        return None
    return (latest / earlier - 1) * 100


def _numeric_series(frame: pd.DataFrame, column: str) -> pd.Series:
    """Return one clean numeric column despite partial/malformed provider data."""
    if frame.empty or column not in frame.columns:
        return pd.Series(dtype="float64")
    values = frame[column]
    if isinstance(values, pd.DataFrame):
        if values.empty:
            return pd.Series(dtype="float64")
        values = values.iloc[:, 0]
    if not isinstance(values, pd.Series):
        return pd.Series(dtype="float64")
    return pd.to_numeric(values, errors="coerce").dropna()


def _snapshot_from_frame(
    symbol: str,
    name_en: str,
    name_zh: str,
    market: str,
    frame: pd.DataFrame,
) -> StockSnapshot:
    close = _numeric_series(frame, "Close")
    volume = _numeric_series(frame, "Volume")
    if len(close) < 2:
        return StockSnapshot(
            symbol, name_en, name_zh, market, None, None, None, None, None, 0.0, 0.0
        )

    latest = float(close.iloc[-1])
    day_change = _percentage_change(latest, float(close.iloc[-2]))
    week_base = float(close.iloc[-6]) if len(close) >= 6 else float(close.iloc[0])
    week_change = _percentage_change(latest, week_base)
    returns = close.pct_change().dropna().tail(20)
    volatility = float(returns.std() * 100) if len(returns) >= 3 else None

    volume_ratio = None
    latest_volume = 0.0
    if not volume.empty:
        latest_volume = float(volume.iloc[-1])
        baseline = volume.iloc[-21:-1].median() if len(volume) > 2 else volume.median()
        if pd.notna(baseline) and float(baseline) > 0:
            volume_ratio = latest_volume / float(baseline)

    safe_day = abs(day_change or 0.0)
    safe_volume_ratio = max(volume_ratio or 0.0, 0.0)
    activity_score = (
        math.log10(max(latest_volume, 1.0)) * 6
        + safe_volume_ratio * 18
        + safe_day * 2.5
    )
    anomaly_score = (
        safe_day * 1.1
        + max(safe_volume_ratio - 1.0, 0.0) * 4.5
        + (volatility or 0.0) * 0.35
    )
    return StockSnapshot(
        symbol=symbol,
        name_en=name_en,
        name_zh=name_zh,
        market=market,
        price=latest,
        day_change=day_change,
        week_change=week_change,
        volume_ratio=volume_ratio,
        volatility=volatility,
        activity_score=activity_score,
        anomaly_score=anomaly_score,
    )


def fetch_market_snapshots(market: str) -> tuple[StockSnapshot, ...]:
    """Load an opt-in regional universe sequentially and calculate signals."""
    selected = normalize_market(market)
    universe = MARKET_UNIVERSES[selected]
    snapshots: list[StockSnapshot] = []
    for symbol, name_en, name_zh in universe:
        try:
            frame = fetch_stock_history(symbol, "1mo")
        except (StockDataError, Exception):
            frame = pd.DataFrame()
        snapshots.append(_snapshot_from_frame(symbol, name_en, name_zh, selected, frame))
    return tuple(snapshots)


def fetch_benchmarks() -> tuple[BenchmarkSnapshot, ...]:
    snapshots: list[BenchmarkSnapshot] = []
    for symbol, name_en, name_zh in BENCHMARKS:
        try:
            frame = fetch_stock_history(symbol, "1mo")
        except (StockDataError, Exception):
            frame = pd.DataFrame()
        close = _numeric_series(frame, "Close")
        change = None
        if len(close) >= 2:
            change = _percentage_change(float(close.iloc[-1]), float(close.iloc[-2]))
        snapshots.append(BenchmarkSnapshot(symbol, name_en, name_zh, change))
    return tuple(snapshots)


def _fallback_market_snapshots(market: str) -> tuple[StockSnapshot, ...]:
    """Return regional research shortcuts without a provider request."""
    selected = normalize_market(market)
    return tuple(
        StockSnapshot(
            symbol=symbol,
            name_en=name_en,
            name_zh=name_zh,
            market=selected,
            price=None,
            day_change=None,
            week_change=None,
            volume_ratio=None,
            volatility=None,
            activity_score=float(len(MARKET_UNIVERSES[selected]) - index),
            anomaly_score=0.0,
        )
        for index, (symbol, name_en, name_zh) in enumerate(MARKET_UNIVERSES[selected])
    )


def _fallback_benchmarks() -> tuple[BenchmarkSnapshot, ...]:
    return tuple(
        BenchmarkSnapshot(symbol, name_en, name_zh, None)
        for symbol, name_en, name_zh in BENCHMARKS
    )


def build_market_brief(market: str) -> MarketBrief:
    """Build a health-check-safe homepage market brief.

    Batch-downloading a regional universe as the Streamlit process starts can
    trigger Yahoo rate limits and crash curl_cffi before Community Cloud's
    health check completes. Live homepage quotes are therefore opt-in. A user
    can still open any shortcut and fetch that one security for its report.
    """
    live_homepage = os.getenv("FINSIGHT_LIVE_HOMEPAGE", "0") == "1"
    snapshots = (
        fetch_market_snapshots(market)
        if live_homepage
        else _fallback_market_snapshots(market)
    )
    live_items = [item for item in snapshots if item.price is not None]
    popular = sorted(snapshots, key=lambda item: item.activity_score, reverse=True)[:4]
    unusual = sorted(snapshots, key=lambda item: item.anomaly_score, reverse=True)[:3]

    focus = None
    if live_items:
        focus = max(
            live_items,
            key=lambda item: (item.week_change or -999.0)
            - (item.volatility or 0.0) * 0.35
            + min(item.volume_ratio or 0.0, 2.0),
        )
    elif snapshots:
        # Keep the regional research shortcut visible during a temporary data
        # outage. The card clearly shows unavailable live values and does not
        # pretend the fallback is a current recommendation.
        focus = snapshots[0]

    return MarketBrief(
        market=normalize_market(market),
        popular=tuple(popular),
        unusual=tuple(unusual),
        benchmarks=fetch_benchmarks() if live_homepage else _fallback_benchmarks(),
        focus=focus,
        live=bool(live_items),
    )


def infer_market_from_symbol(symbol: str, fallback: str = "US") -> str:
    inferred = market_from_symbol(symbol)
    return inferred if inferred in VALID_MARKETS else normalize_market(fallback)


def smart_resolve_symbol(raw_input: str, selected_market: str) -> tuple[str, str]:
    """Backward-compatible wrapper around the canonical V10 resolver."""
    security = resolve_security(raw_input, normalize_market(selected_market))
    if security is None:
        return "", normalize_market(selected_market)
    return security.yahoo_symbol, security.market
