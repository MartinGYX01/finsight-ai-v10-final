"""FinSight AI V10 — evidence-led global equity research."""

from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from modules.data_fetcher import StockDataError
from modules.design_system import apply_design, initialize_preferences
from modules.home_page import (
    cached_market_brief,
    region_preference,
    render_education,
    render_hero,
    render_market_cards,
    render_recent,
    render_search,
    render_topbar,
)
from modules.product_i18n import t
from modules.report_page import render_report
from modules.security_master import market_from_symbol, resolve_security


st.set_page_config(
    page_title="FinSight AI · Evidence-led equity research",
    page_icon=":material/finance_mode:",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={"About": "FinSight AI is an educational equity-research workspace."},
)

load_dotenv()
for setting in ("OPENAI_API_KEY", "OPENAI_MODEL", "TUSHARE_TOKEN"):
    if os.getenv(setting):
        continue
    try:
        value = st.secrets[setting]
    except (FileNotFoundError, KeyError):
        continue
    if value:
        os.environ[setting] = str(value)


language, theme = initialize_preferences()
apply_design(theme)
new_language, new_theme = render_topbar(language, theme)
if new_language != language or new_theme != theme:
    st.session_state.language = new_language
    st.session_state.theme = new_theme
    st.query_params["lang"] = new_language
    st.query_params["theme"] = new_theme
    st.rerun()

st.query_params["lang"] = language
st.query_params["theme"] = theme

render_hero(language)

preference = region_preference()
default_market = st.session_state.get("selected_market") or preference.market
if default_market not in {"All", "US", "China A", "Hong Kong", "Malaysia", "Singapore"}:
    default_market = "All"

submitted, query, selected_market, period = render_search(language, default_market)
st.session_state.selected_market = selected_market

if submitted:
    security = resolve_security(query, selected_market)
    if security is None:
        st.error(t(language, "search_error"))
    else:
        recent_queries = [item for item in st.session_state.get("recent_queries", []) if item["symbol"] != security.yahoo_symbol]
        recent_queries.insert(0, {"symbol": security.yahoo_symbol, "market": security.market, "name": security.display_name(language)})
        st.session_state.recent_queries = recent_queries[:5]
        st.session_state.active_symbol = security.yahoo_symbol
        st.session_state.active_market = security.market
        st.session_state.active_period = period
        st.session_state.search_query = query
        st.query_params["symbol"] = security.yahoo_symbol
        st.query_params["period"] = period
        st.rerun()

query_symbol = str(st.query_params.get("symbol") or "").strip()
if query_symbol and not st.session_state.get("active_symbol"):
    query_security = resolve_security(query_symbol, market_from_symbol(query_symbol), allow_remote=False)
    if query_security:
        st.session_state.active_symbol = query_security.yahoo_symbol
        st.session_state.active_market = query_security.market
        st.session_state.active_period = str(st.query_params.get("period") or "5y")

render_education(language)

brief_market = selected_market if selected_market != "All" else preference.market
try:
    market_brief = cached_market_brief(brief_market)
except Exception:
    market_brief = None
if market_brief is not None:
    render_market_cards(language, market_brief)
render_recent(language)

active_symbol = st.session_state.get("active_symbol")
if active_symbol:
    active_market = st.session_state.get("active_market") or market_from_symbol(active_symbol)
    security = resolve_security(active_symbol, active_market, allow_remote=False)
    if security is None:
        security = resolve_security(active_symbol, active_market, allow_remote=True)
    if security:
        try:
            render_report(security, st.session_state.get("active_period", "5y"), language)
        except StockDataError:
            st.error(t(language, "data_error"))
        except Exception as error:
            if os.getenv("FINSIGHT_DEBUG") == "1":
                st.exception(error)
            else:
                st.error(t(language, "data_error"))

st.markdown(
    f'<div class="footer-note">FinSight AI · {t(language, "disclaimer")} · '
    f'Data sources remain subject to provider terms and availability.</div>',
    unsafe_allow_html=True,
)
