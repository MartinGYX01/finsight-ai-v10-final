from __future__ import annotations

import pandas as pd
import streamlit as st

import modules.report_page as report_page
from modules.data_pipeline import ResearchBundle
from modules.design_system import apply_design
from modules.security_master import resolve_security


st.set_page_config(layout="wide")
apply_design("light")
index = pd.date_range("2022-12-31", periods=4, freq="YE")
annuals = pd.DataFrame({
    "revenue": [100e9, 130e9, 180e9, 250e9],
    "gross_profit": [18e9, 22e9, 28e9, 35e9],
    "operating_income": [7e9, 8e9, 9e9, 11e9],
    "net_income": [5e9, 8e9, 10e9, 12e9],
    "ocf": [6e9, 7e9, 5e9, 6e9],
    "capex": [-2e9, -2e9, -2.5e9, -3e9],
    "assets": [100e9, 120e9, 140e9, 160e9],
    "equity": [70e9, 82e9, 94e9, 110e9],
    "debt": [25e9, 28e9, 34e9, 38e9],
    "receivables": [12e9, 18e9, 30e9, 42e9],
    "inventory": [9e9, 12e9, 16e9, 21e9],
    "shares": [19.8e9] * 4,
}, index=index)
prices = pd.DataFrame({"Close": [10, 14, 9, 18, 12, 23, 16, 28], "Volume": [1e6] * 8}, index=pd.date_range("2025-01-01", periods=8))
bundle = ResearchBundle(
    symbol="601138.SS", market="China A", period="5y",
    profile={"company_name": "Foxconn Industrial Internet Co., Ltd.", "exchange": "SHH", "currency": "CNY", "financial_currency": "CNY", "sector": "Technology", "industry": "Communication Equipment", "country": "China", "market_cap": 500e9, "trailing_pe": 28.1, "forward_pe": 15.9, "business_summary": "Original provider English description.", "data_provider": "Yahoo Finance"},
    history=prices, annuals=annuals, financial_latest={},
    news=[{"title": "Company reports annual results", "publisher": "Test wire", "published_date": "18 Jul 2026", "link": None, "category": "earnings", "analysis_scope": "headline_only"}],
    sources=["Yahoo Finance", "Test annual statements"], loaded_at="2026-07-18T06:00:00+00:00",
)
report_page.cached_bundle = lambda symbol, market, period: bundle
report_page.cached_benchmark = lambda market, period: ("000001.SS", "上证指数", prices.copy())
security = resolve_security("601138", "China A", allow_remote=False)
report_page.render_report(security, "5y", "zh")

