"""Compact, search-first homepage components."""

from __future__ import annotations

import html

import streamlit as st

from modules.design_system import render_market_scene
from modules.market_intelligence import MarketBrief, RegionPreference, build_market_brief, detect_preferred_market
from modules.product_i18n import format_percent, t
from modules.security_master import Security, search_options


MARKETS = ("All", "US", "China A", "Hong Kong", "Malaysia", "Singapore")
MARKET_LABELS = {
    "en": {"All": "All markets", "US": "US", "China A": "China A", "Hong Kong": "Hong Kong", "Malaysia": "Malaysia", "Singapore": "Singapore"},
    "zh": {"All": "全部市场", "US": "美股", "China A": "A股", "Hong Kong": "港股", "Malaysia": "马股", "Singapore": "新加坡"},
}


def region_preference() -> RegionPreference:
    if "region_preference" not in st.session_state:
        st.session_state.region_preference = detect_preferred_market(
            getattr(st.context, "timezone", None),
            getattr(st.context, "locale", None),
            getattr(st.context, "ip_address", None),
        )
    return st.session_state.region_preference


@st.cache_data(ttl=300, show_spinner=False)
def cached_market_brief(market: str) -> MarketBrief:
    return build_market_brief(market)


def render_topbar(language: str, theme: str) -> tuple[str, str]:
    brand, controls = st.columns([5, 3], vertical_alignment="center")
    with brand:
        st.markdown(
            '<div class="fs-brand"><span class="fs-mark" aria-hidden="true"></span>'
            '<span>FinSight AI<div class="fs-wordmark-sub">Evidence-led equity research</div></span></div>',
            unsafe_allow_html=True,
        )
    with controls:
        lang_col, theme_col, about_col = st.columns([1, 1.35, .8], vertical_alignment="center")
        with lang_col:
            new_language = st.selectbox(t(language, "language"), ("en", "zh"), index=("en", "zh").index(language), format_func=lambda item: "EN" if item == "en" else "中文", label_visibility="collapsed", key="top_language")
        with theme_col:
            choices = ("system", "light", "dark")
            new_theme = st.selectbox(t(language, "theme"), choices, index=choices.index(theme), format_func=lambda item: t(language, item), label_visibility="collapsed", key="top_theme")
        with about_col:
            st.page_link("pages/about.py", label=t(language, "about"), width="stretch")
    st.markdown('<div class="fs-topbar" aria-hidden="true"></div>', unsafe_allow_html=True)
    return new_language, new_theme


def render_hero(language: str) -> None:
    st.markdown(
        f"""<section class="fs-hero">
        {render_market_scene()}
        <div class="fs-hero-copy">
          <div class="eyebrow">FinSight Research Workspace · V10.1</div>
          <h1>{html.escape(t(language, 'product_value'))}</h1>
          <p>{html.escape(t(language, 'product_detail'))}</p>
        </div></section>""",
        unsafe_allow_html=True,
    )


def render_search(language: str, selected_market: str) -> tuple[bool, str, str, str]:
    labels = MARKET_LABELS[language]
    market = st.segmented_control(
        t(language, "market"),
        MARKETS,
        default=selected_market,
        format_func=lambda item: labels[item],
        key="market_segment",
        width="stretch",
    ) or selected_market
    options = search_options(language, market)
    by_symbol = {item.yahoo_symbol: item for item in options}
    current = str(st.session_state.get("search_query") or "")
    values = [item.yahoo_symbol for item in options]
    if current and current not in values:
        values.insert(0, current)
    with st.form("global_search", border=True):
        search_col, period_col, submit_col = st.columns([5.6, 1.2, 1.4], vertical_alignment="bottom")
        with search_col:
            query = st.selectbox(
                t(language, "search_label"), values,
                format_func=lambda value: by_symbol[value].display_label(language) if value in by_symbol else value,
                placeholder=t(language, "search_placeholder"),
                accept_new_options=True,
                key="security_search_box",
                help=t(language, "search_help"),
            )
        with period_col:
            period = st.selectbox(t(language, "period"), ("1y", "3y", "5y", "10y", "max"), index=2, key="period_select")
        with submit_col:
            submitted = st.form_submit_button(t(language, "start_analysis"), type="primary", width="stretch")
    return submitted, str(query or ""), market, period


def render_education(language: str) -> None:
    st.markdown(f'<div class="fs-section-head"><h2>{html.escape(t(language, "how_to_use"))}</h2></div>', unsafe_allow_html=True)
    columns = st.columns(3)
    for index, column in enumerate(columns, 1):
        with column:
            st.markdown(f'<div class="fs-card"><h3>{html.escape(t(language, f"how_{index}"))}</h3><p>{html.escape(t(language, f"how_{index}_body"))}</p></div>', unsafe_allow_html=True)


def _activate(symbol: str, market: str) -> None:
    st.session_state.active_symbol = symbol
    st.session_state.active_market = market
    st.session_state.search_query = symbol
    st.query_params["symbol"] = symbol


def render_market_cards(language: str, brief: MarketBrief) -> None:
    st.markdown(f'<div class="fs-section"><div class="fs-section-head"><h2>{html.escape(t(language, "popular_now"))}</h2><p>{html.escape(t(language, "not_recommendation"))}</p></div></div>', unsafe_allow_html=True)
    cards = st.columns(min(4, max(1, len(brief.popular))))
    for card, item in zip(cards, brief.popular):
        with card:
            name = item.name_zh if language == "zh" else item.name_en
            change = item.day_change / 100 if item.day_change is not None else None
            st.markdown(f'<div class="fs-card"><div class="eyebrow">{html.escape(item.market)}</div><h3>{html.escape(name)}</h3><p class="ticker">{html.escape(item.symbol)}</p><p class="{ "metric-positive" if (change or 0) >= 0 else "metric-negative" }">{html.escape(format_percent(change, language, signed=True))}</p></div>', unsafe_allow_html=True)
            if st.button(t(language, "analyze"), key=f"popular_{item.symbol}", width="stretch"):
                _activate(item.symbol, item.market)
                st.rerun()

    st.markdown(f'<div class="fs-section"><div class="fs-section-head"><h3>{html.escape(t(language, "unusual_activity"))}</h3></div></div>', unsafe_allow_html=True)
    cols = st.columns(min(3, max(1, len(brief.unusual))))
    for col, item in zip(cols, brief.unusual):
        with col:
            name = item.name_zh if language == "zh" else item.name_en
            direction = "↑" if (item.day_change or 0) >= 0 else "↓"
            st.markdown(f'<div class="fs-kpi"><div class="label">{html.escape(name)} · {html.escape(item.symbol)}</div><div class="value">{direction} {html.escape(format_percent((item.day_change or 0)/100, language))}</div></div>', unsafe_allow_html=True)


def render_recent(language: str) -> None:
    reports: list[dict[str, str]] = st.session_state.get("recent_reports", [])
    queries: list[dict[str, str]] = st.session_state.get("recent_queries", [])
    recent = reports + [item for item in queries if item["symbol"] not in {report["symbol"] for report in reports}]
    recent = recent[:5]
    if not recent:
        return
    st.markdown(f'<div class="fs-section-head"><h3>{html.escape(t(language, "recent_reports"))}</h3></div>', unsafe_allow_html=True)
    cols = st.columns(min(5, len(recent)))
    for col, item in zip(cols, recent):
        with col:
            if st.button(f"{item['name']}\n{item['symbol']}", key=f"recent_{item['symbol']}", width="stretch"):
                _activate(item["symbol"], item["market"])
                st.rerun()
