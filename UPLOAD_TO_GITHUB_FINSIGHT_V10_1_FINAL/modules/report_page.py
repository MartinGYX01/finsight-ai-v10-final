"""Progressive, risk-first report page for FinSight AI V10."""

from __future__ import annotations

from datetime import datetime
import html
import json
from typing import Any, Mapping

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from modules.ai_explainer import AIExplanationError, enabled as ai_enabled, generate_explanation
from modules.data_pipeline import (
    ResearchBundle,
    aligned_performance,
    fetch_benchmark_history,
    fetch_peer_comparison,
    fetch_research_bundle,
)
from modules.news_analysis import label_headline_sentiment
from modules.product_i18n import format_date, format_money, format_number, format_percent, localize_term, t
from modules.report_content import build_catalysts_and_falsifiers, build_snapshot_content, report_markdown
from modules.research_engine import (
    build_scorecards,
    composite_risk,
    data_quality_summary,
    detect_contradictions,
    enrich_financial_trends,
    price_statistics,
    safe_number,
)
from modules.security_master import Security


REPORT_VERSION = "V10.1 Cloud Safe"


@st.cache_data(ttl=900, show_spinner=False)
def cached_bundle(symbol: str, market: str, period: str) -> ResearchBundle:
    return fetch_research_bundle(symbol, market, period)


@st.cache_data(ttl=900, show_spinner=False)
def cached_benchmark(market: str, period: str):
    return fetch_benchmark_history(market, period)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_peers(symbol: str, market: str) -> pd.DataFrame:
    return fetch_peer_comparison(symbol, market)


@st.cache_data(ttl=21600, show_spinner=False)
def cached_ai_note(serialized_payload: str, language: str) -> str:
    return generate_explanation(json.loads(serialized_payload), language)


def _ensure_trends(bundle: ResearchBundle) -> pd.DataFrame:
    if not bundle.annuals.empty:
        return bundle.annuals
    latest = bundle.financial_latest
    if not any(value is not None for value in latest.values()):
        return pd.DataFrame()
    period = pd.Timestamp(datetime.now().year - 1, 12, 31)
    frame = pd.DataFrame(
        [{
            "revenue": latest.get("revenue"), "net_income": latest.get("net_income"),
            "assets": latest.get("total_assets"), "equity": latest.get("stockholders_equity"),
            "debt": latest.get("total_debt"), "ocf": latest.get("operating_cash_flow"),
        }], index=[period]
    )
    frame.attrs["data_provider"] = "Latest available statement snapshot"
    return enrich_financial_trends(frame)


def _company_identity(security: Security, bundle: ResearchBundle, language: str) -> tuple[str, str]:
    if security.market == "China A":
        return security.display_name(language), security.exchange_name(language)
    name = str(bundle.profile.get("company_name") or security.display_name(language))
    exchange = str(bundle.profile.get("exchange_name") or bundle.profile.get("exchange") or security.exchange_name(language))
    return name, localize_term(exchange, language)


def _render_header(language: str, company: str, security: Security, exchange: str, bundle: ResearchBundle, price: Mapping[str, Any], quality: Mapping[str, Any]) -> None:
    identity, actions = st.columns([4.8, 2.2], vertical_alignment="center")
    with identity:
        st.markdown(f'<div class="eyebrow">{html.escape(security.market)} · {html.escape(exchange)}</div><h1 style="margin:.25rem 0 .2rem">{html.escape(company)}</h1><p class="ticker" style="margin:0;color:var(--muted)">{html.escape(security.yahoo_symbol)} · {html.escape(str(bundle.profile.get("currency") or security.currency))}</p>', unsafe_allow_html=True)
    with actions:
        add_col, share_col = st.columns(2)
        with add_col:
            if st.button(t(language, "add_watchlist"), key=f"watch_{security.yahoo_symbol}", width="stretch"):
                watchlist = st.session_state.setdefault("watchlist", [])
                if security.yahoo_symbol not in watchlist:
                    watchlist.append(security.yahoo_symbol)
        with share_col:
            if st.button(t(language, "share"), key=f"share_{security.yahoo_symbol}", width="stretch"):
                st.session_state.show_share_url = True
        if st.session_state.get("show_share_url"):
            st.code(f"?symbol={security.yahoo_symbol}&lang={language}&theme={st.session_state.get('theme','system')}", language=None)

    currency = bundle.profile.get("currency") or security.currency
    metric_cols = st.columns(4)
    metric_cols[0].metric(t(language, "current_price"), format_money(price.get("latest"), currency, language))
    metric_cols[1].metric(t(language, "daily_change"), format_percent(price.get("daily_change"), language, signed=True))
    metric_cols[2].metric(t(language, "report_time"), format_date(bundle.loaded_at, language))
    metric_cols[3].metric(t(language, "completeness"), f"{quality.get('completeness', 0)}%")


def _render_risk_banner(language: str, risk: Mapping[str, Any]) -> None:
    label_key = f"{str(risk['label']).lower()}_risk"
    reasons = ", ".join(risk.get("reasons") or []) or t(language, "unavailable")
    if language == "zh":
        reasons = reasons.replace("high historical volatility", "历史波动较高").replace("moderate historical volatility", "历史波动中等").replace("deep historical drawdown", "历史最大回撤较深").replace("meaningful historical drawdown", "历史回撤较明显").replace("weak earnings cash conversion", "盈利现金转化偏弱").replace("high debt relative to assets", "债务相对资产偏高")
    level_map = {"Low": "低", "Moderate": "中等", "High": "高", "Unknown": "未知"}
    balance_level = level_map.get(str(risk["balance_sheet_risk"]), str(risk["balance_sheet_risk"])) if language == "zh" else str(risk["balance_sheet_risk"])
    market_level = level_map.get(str(risk["market_price_risk"]), str(risk["market_price_risk"])) if language == "zh" else str(risk["market_price_risk"])
    st.markdown(f'<div class="risk-banner"><div class="risk-badge">! {html.escape(t(language, label_key))} · {risk["score"]}/100</div><div><strong>{html.escape(t(language, "risk_context"))}</strong><br><span style="color:var(--muted)">{html.escape(reasons)} · {"资产负债表" if language == "zh" else "Balance sheet"}: {html.escape(balance_level)} · {"市场价格" if language == "zh" else "Market price"}: {html.escape(market_level)}</span></div></div>', unsafe_allow_html=True)


def _render_snapshot(language: str, snapshot: Mapping[str, str], scorecards, contradictions) -> None:
    st.markdown(f'<div class="fs-section-head"><h2>{html.escape(t(language, "thesis"))}</h2></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="fs-card"><p style="font-size:1.06rem;color:var(--ink);line-height:1.7">{html.escape(snapshot["thesis"])}</p></div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for col, key, value in zip(cols, ("strongest_evidence", "biggest_concern", "next_validation"), (snapshot["strongest"], snapshot["concern"], snapshot["next_validation"])):
        with col:
            st.markdown(f'<div class="fs-card"><div class="eyebrow">{html.escape(t(language, key))}</div><p style="color:var(--ink)">{html.escape(value)}</p></div>', unsafe_allow_html=True)

    st.caption(t(language, "score_disclaimer"))
    score_cols = st.columns(4)
    for col, card in zip(score_cols, scorecards):
        with col:
            evidence = " · ".join(card.evidence) or t(language, "unavailable")
            missing = ", ".join(card.missing)
            st.markdown(f'<div class="score"><div class="score-top"><b>{html.escape(t(language, card.key))}</b><span class="score-num">{card.score if card.score is not None else "—"}</span></div><small>{html.escape(evidence)}</small>{f"<small>Missing: {html.escape(missing)}</small>" if missing else ""}</div>', unsafe_allow_html=True)
            with st.expander("Formula / 公式"):
                st.caption(card.formula)

    if contradictions:
        st.markdown(f'### {t(language, "fact_comparison")}')
        labels = ("fact", "comparison", "possible_cause", "implication")
        for item in contradictions:
            st.markdown('<div class="chain"><div class="chain-grid">' + "".join(f'<div><b>{html.escape(t(language, key))}</b><span>{html.escape(str(item[key]))}</span></div>' for key in labels) + '</div></div>', unsafe_allow_html=True)


def _price_chart(language: str, history: pd.DataFrame, benchmark: pd.DataFrame, benchmark_label: str) -> go.Figure:
    aligned = aligned_performance(history, benchmark)
    figure = go.Figure()
    if not aligned.empty:
        figure.add_trace(go.Scatter(x=aligned.index, y=aligned["stock"], name="Stock" if language == "en" else "股票", line={"color": "#176b5b", "width": 2.2}))
        figure.add_trace(go.Scatter(x=aligned.index, y=aligned["benchmark"], name=benchmark_label, line={"color": "#8491a3", "width": 1.5, "dash": "dot"}))
    figure.update_layout(height=360, margin={"l": 8, "r": 8, "t": 18, "b": 8}, hovermode="x unified", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend={"orientation": "h", "y": 1.05}, yaxis_title="Indexed value" if language == "en" else "归一化指数")
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor="rgba(130,140,150,.18)")
    return figure


def _financial_chart(language: str, trends: pd.DataFrame, currency: str | None) -> go.Figure:
    figure = go.Figure()
    labels = {"revenue": "营业收入" if language == "zh" else "Revenue", "net_income": "净利润" if language == "zh" else "Net income", "ocf": "经营现金流" if language == "zh" else "Operating cash flow", "fcf": "自由现金流" if language == "zh" else "Free cash flow"}
    colors = {"revenue": "#176b5b", "net_income": "#3f6ea8", "ocf": "#c7872f", "fcf": "#8a5aa5"}
    for key in labels:
        if key in trends and not trends[key].dropna().empty:
            figure.add_trace(go.Bar(x=trends.index, y=trends[key], name=labels[key], marker_color=colors[key]))
    figure.update_layout(height=390, barmode="group", margin={"l": 8, "r": 8, "t": 18, "b": 8}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", legend={"orientation": "h", "y": 1.08}, yaxis_title=currency or "")
    figure.update_yaxes(gridcolor="rgba(130,140,150,.18)")
    return figure


def _display_trend_table(language: str, trends: pd.DataFrame, currency: str | None) -> None:
    if trends.empty:
        st.info(t(language, "unavailable"))
        return
    columns = [key for key in ("revenue", "gross_margin", "operating_margin", "net_margin", "net_income", "ocf", "fcf", "roe", "roic_proxy", "debt", "shares") if key in trends]
    table = trends[columns].tail(5).copy()
    table.index = [str(value.year) if hasattr(value, "year") else str(value) for value in table.index]
    percent_cols = {"gross_margin", "operating_margin", "net_margin", "roe", "roic_proxy"}
    money_cols = {"revenue", "net_income", "ocf", "fcf", "debt"}
    for column in table:
        if column in percent_cols:
            table[column] = table[column].map(lambda value: format_percent(value, language))
        elif column in money_cols:
            table[column] = table[column].map(lambda value: format_money(value, currency, language))
        else:
            table[column] = table[column].map(lambda value: format_number(value, language))
    st.dataframe(table.T, width="stretch")


def _render_peer_table(language: str, frame: pd.DataFrame) -> None:
    if frame.empty:
        st.info(t(language, "unavailable"))
        return
    table = frame.copy()
    for column in ("revenue_growth", "net_margin", "roe"):
        if column in table:
            table[column] = table[column].map(lambda value: format_percent(value, language))
    for column in ("trailing_pe", "forward_pe", "beta", "debt_to_equity"):
        if column in table:
            table[column] = table[column].map(lambda value: format_number(value, language, 2))
    st.dataframe(table, width="stretch")


def _ai_payload(security: Security, company: str, bundle: ResearchBundle, trends: pd.DataFrame, price, risk, scorecards, contradictions, quality, snapshot) -> dict[str, Any]:
    annuals = trends.reset_index(names="period").tail(5).copy() if not trends.empty else pd.DataFrame()
    if not annuals.empty:
        annuals["period"] = annuals["period"].astype(str)
    return {
        "security": security.public_dict(), "company": company,
        "profile_metrics": {key: bundle.profile.get(key) for key in ("sector", "industry", "country", "currency", "market_cap", "trailing_pe", "forward_pe", "price_to_book", "price_to_sales", "enterprise_to_ebitda")},
        "annual_financials": annuals.where(pd.notna(annuals), None).to_dict("records") if not annuals.empty else [],
        "price_statistics": dict(price), "composite_risk": dict(risk),
        "scores": [{"key": item.key, "score": item.score, "evidence": item.evidence, "missing": item.missing, "formula": item.formula} for item in scorecards],
        "contradictions": contradictions, "snapshot": dict(snapshot), "data_quality": dict(quality),
        "news_headlines": bundle.news, "sources": bundle.sources,
    }


def render_report(security: Security, period: str, language: str) -> None:
    with st.status(t(language, "loading_analysis"), expanded=False) as status:
        bundle = cached_bundle(security.yahoo_symbol, security.market, period)
        status.update(label=t(language, "loading_analysis"), state="complete")
    trends = _ensure_trends(bundle)
    price = price_statistics(bundle.history)
    company, exchange = _company_identity(security, bundle, language)
    risk = composite_risk(price, trends)
    scorecards = build_scorecards(trends, bundle.profile, price)
    contradictions = detect_contradictions(trends, bundle.profile, price)
    quality = data_quality_summary(bundle.profile, trends, bundle.news, price, bundle.sources)
    snapshot = build_snapshot_content(language, company, trends, bundle.profile, price, risk)
    generated_at = bundle.loaded_at

    recent = [item for item in st.session_state.get("recent_reports", []) if item["symbol"] != security.yahoo_symbol]
    recent.insert(0, {"symbol": security.yahoo_symbol, "market": security.market, "name": company})
    st.session_state.recent_reports = recent[:5]

    st.markdown('<div id="report"></div>', unsafe_allow_html=True)
    _render_header(language, company, security, exchange, bundle, price, quality)
    _render_risk_banner(language, risk)
    st.markdown(f'<div class="quality-strip"><span><b>{html.escape(t(language,"source"))}:</b> {html.escape(", ".join(quality["sources"]))}</span><span><b>{html.escape(t(language,"latest_financial_period"))}:</b> {html.escape(str(quality["latest_financial_period"] or t(language,"unavailable")))}</span><span><b>{html.escape(t(language,"confidence"))}:</b> {html.escape(str(quality["confidence"]))}</span><span><b>{html.escape(t(language,"report_version"))}:</b> {REPORT_VERSION}</span></div>', unsafe_allow_html=True)

    labels = ("investment_snapshot", "financial_trends", "peer_comparison", "valuation", "risk", "news", "data_sources")
    tabs = st.tabs([t(language, key) for key in labels])

    with tabs[0]:
        _render_snapshot(language, snapshot, scorecards, contradictions)
        if ai_enabled():
            with st.expander("AI research note" if language == "en" else "AI 深度研究说明", expanded=False):
                try:
                    payload = _ai_payload(security, company, bundle, trends, price, risk, scorecards, contradictions, quality, snapshot)
                    st.markdown(cached_ai_note(json.dumps(payload, ensure_ascii=False, default=str, sort_keys=True), language))
                    st.caption("One model call over verified structured facts · 对已验证结构化数据仅调用一次模型")
                except AIExplanationError:
                    st.info("AI explanation is temporarily unavailable; deterministic analysis remains complete." if language == "en" else "AI 说明暂时不可用；上方确定性分析仍然完整。")

    with tabs[1]:
        if trends.empty:
            st.info(t(language, "unavailable"))
        else:
            st.plotly_chart(_financial_chart(language, trends.tail(5), bundle.profile.get("financial_currency") or bundle.profile.get("currency")), width="stretch", config={"displayModeBar": False})
            _display_trend_table(language, trends, bundle.profile.get("financial_currency") or bundle.profile.get("currency"))
            st.markdown(f'### {t(language, "earnings_quality")}')
            latest = trends.iloc[-1]
            values = (("OCF / net income", latest.get("ocf_to_net_income")), ("FCF / net income", latest.get("fcf_to_net_income")), ("Receivables / revenue", latest.get("receivables_to_revenue")), ("Inventory / revenue", latest.get("inventory_to_revenue")))
            cols = st.columns(4)
            for col, (label, value) in zip(cols, values):
                col.metric(label, format_number(value, language, 2))

    with tabs[2]:
        st.caption(t(language, "peer_method"))
        if st.button(t(language, "load_peers"), key=f"peers_{security.yahoo_symbol}"):
            st.session_state[f"show_peers_{security.yahoo_symbol}"] = True
        if st.session_state.get(f"show_peers_{security.yahoo_symbol}"):
            with st.spinner(t(language, "loading_peers")):
                _render_peer_table(language, cached_peers(security.yahoo_symbol, security.market))

    with tabs[3]:
        st.caption(t(language, "valuation_note"))
        valuation_metrics = (("Trailing P/E", bundle.profile.get("trailing_pe")), ("Forward P/E", bundle.profile.get("forward_pe")), ("Price / book", bundle.profile.get("price_to_book")), ("Price / sales", bundle.profile.get("price_to_sales")), ("EV / EBITDA", bundle.profile.get("enterprise_to_ebitda")))
        cols = st.columns(5)
        for col, (label, value) in zip(cols, valuation_metrics):
            col.metric(label, format_number(value, language, 2))
        if bundle.profile.get("trailing_pe") and bundle.profile.get("forward_pe"):
            trailing, forward = float(bundle.profile["trailing_pe"]), float(bundle.profile["forward_pe"])
            expectation = (trailing / forward - 1) if forward else None
            st.info((f"预期市盈率比历史市盈率低 {format_percent(expectation, 'zh')}；这代表市场数据中包含盈利改善预期，而不是已经实现的结果。" if language == "zh" else f"Forward P/E is {format_percent(expectation)} below trailing P/E. This reflects an embedded earnings-improvement expectation, not a realized result."))

    with tabs[4]:
        bench_symbol, bench_label, benchmark = cached_benchmark(security.market, period)
        st.markdown(f'### {t(language, "price_benchmark")}')
        st.caption(f"{t(language, 'benchmark_note')} · {bench_label} ({bench_symbol})")
        st.plotly_chart(_price_chart(language, bundle.history, benchmark, bench_label), width="stretch", config={"displayModeBar": False})
        risk_cols = st.columns(4)
        for col, (label, value) in zip(risk_cols, (("Annualized volatility", price.get("annualized_volatility")), ("Maximum drawdown", price.get("maximum_drawdown")), ("Period return", price.get("period_return")), ("Data points", price.get("data_points")))):
            col.metric(label, format_percent(value, language) if label != "Data points" else format_number(value, language, 0))
        catalysts, falsifiers = build_catalysts_and_falsifiers(language, trends, bundle.profile)
        left, right = st.columns(2)
        with left:
            st.markdown(f'### {t(language, "catalysts")}')
            for item in catalysts: st.markdown(f"- {item}")
        with right:
            st.markdown(f'### {t(language, "falsifiers")}')
            for item in falsifiers: st.markdown(f"- {item}")

    with tabs[5]:
        st.warning(f"**{t(language, 'headline_only')}** · {t(language, 'news_scope')}")
        if not bundle.news:
            st.info(t(language, "no_news"))
        for item in bundle.news:
            sentiment = label_headline_sentiment(str(item.get("title") or ""))
            with st.container(border=True):
                st.markdown(f"**{item.get('title')}**")
                st.caption(f"{item.get('publisher')} · {item.get('published_date') or t(language,'unavailable')} · {item.get('category')} · {sentiment}")
                if item.get("link"): st.link_button(t(language, "source"), str(item["link"]))

    with tabs[6]:
        quality_cols = st.columns(4)
        quality_cols[0].metric(t(language, "completeness"), f"{quality['completeness']}%")
        quality_cols[1].metric(t(language, "confidence"), str(quality["confidence"]))
        quality_cols[2].metric(t(language, "missing_fields"), str(quality["missing_count"]))
        quality_cols[3].metric(t(language, "latest_financial_period"), str(quality["latest_financial_period"] or t(language,"unavailable")))
        st.markdown(f"**{t(language, 'source')}:** " + ", ".join(quality["sources"]))
        st.markdown(f"**{t(language, 'news_period')}:** {quality['news_period'] or t(language,'unavailable')}")
        st.markdown(f"**{t(language, 'missing_fields')}:** {', '.join(quality['missing_fields']) or '—'}")
        st.info(f"{t(language, 'limitations')}: {quality['limitations']}")
        with st.expander(t(language, "company_profile")):
            st.markdown(f"**{localize_term(bundle.profile.get('sector'), language)} · {localize_term(bundle.profile.get('industry'), language)} · {localize_term(bundle.profile.get('country'), language)}**")
            st.caption(t(language, "provider_text_note"))
            st.write(bundle.profile.get("business_summary") or t(language, "unavailable"))

        markdown = report_markdown(language=language, company=company, symbol=security.yahoo_symbol, exchange=exchange, profile=bundle.profile, trends=trends, price=price, risk=risk, snapshot=snapshot, quality=quality, sources=bundle.sources, generated_at=generated_at)
        st.download_button(t(language, "export_markdown"), markdown, file_name=f"finsight_{security.yahoo_symbol.replace('.','_')}_{language}.md", mime="text/markdown", width="stretch")
        st.markdown(f'### {t(language, "feedback")}')
        yes, no = st.columns(2)
        if yes.button(t(language, "useful"), key=f"useful_{security.yahoo_symbol}", width="stretch"): st.session_state.report_feedback = "useful"
        if no.button(t(language, "not_useful"), key=f"not_useful_{security.yahoo_symbol}", width="stretch"): st.session_state.report_feedback = "not_useful"
        if st.session_state.get("report_feedback"): st.success(t(language, "feedback_thanks"))

    st.markdown(f'<div class="footer-note">{html.escape(t(language, "disclaimer"))}</div>', unsafe_allow_html=True)
