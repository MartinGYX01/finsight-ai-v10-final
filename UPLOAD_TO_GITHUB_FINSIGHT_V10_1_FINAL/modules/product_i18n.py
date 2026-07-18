"""Centralized bilingual product copy and locale-aware formatting."""

from __future__ import annotations

from datetime import date, datetime
import math
from typing import Any


COPY: dict[str, dict[str, str]] = {
    "en": {
        "product_value": "Research a global stock in minutes—not hours.",
        "product_detail": "Find the right listing, inspect verified fundamentals, compare risk and valuation, then read the evidence behind every conclusion.",
        "search_label": "Search companies, aliases or stock codes",
        "search_placeholder": "Try 601138, 工业富联, Tencent, Apple or 1155.KL",
        "start_analysis": "Start analysis",
        "market": "Market",
        "period": "Price period",
        "all_markets": "All markets",
        "recent_popular": "Popular research starting points",
        "how_to_use": "A disciplined three-step workflow",
        "how_1": "1 · Find the correct listing",
        "how_1_body": "Search by name, alias, pinyin or code. Confirm the company, exchange and currency before analysis.",
        "how_2": "2 · Read risk before return",
        "how_2_body": "Separate balance-sheet risk from market-price risk. A strong company can still be a volatile stock.",
        "how_3": "3 · Verify before deciding",
        "how_3_body": "Check the fiscal period, data completeness, peer median and source limitations. This tool does not know your portfolio.",
        "market_overview": "Market overview",
        "popular_now": "Popular now",
        "unusual_activity": "Unusual activity",
        "today_focus": "Today's research focus",
        "not_recommendation": "Research starting point · not a buy recommendation",
        "analyze": "Analyze",
        "about": "About",
        "watchlist": "Watchlist",
        "theme": "Theme",
        "language": "Language",
        "system": "System",
        "light": "Light",
        "dark": "Dark",
        "investment_snapshot": "Investment snapshot",
        "financial_trends": "Financial trends",
        "peer_comparison": "Peer comparison",
        "valuation": "Valuation",
        "risk": "Risk",
        "news": "News",
        "data_sources": "Data & sources",
        "current_price": "Current price",
        "daily_change": "Daily change",
        "report_time": "Report time",
        "data_time": "Data time",
        "completeness": "Data completeness",
        "high_risk": "HIGH RISK",
        "moderate_risk": "MODERATE RISK",
        "low_risk": "LOW RISK",
        "risk_context": "Composite screening label based on historical price risk, drawdown and available fundamentals—not a loss probability.",
        "thesis": "One-sentence thesis",
        "strongest_evidence": "Strongest evidence",
        "biggest_concern": "Biggest concern",
        "next_validation": "What to validate next",
        "business_quality": "Business quality",
        "growth_profitability": "Growth & profitability",
        "balance_cashflow": "Balance sheet & cash flow",
        "valuation_market_risk": "Valuation & market risk",
        "score_disclaimer": "Independent screening scores. Each score shows its evidence and missing fields; none is a probability or recommendation.",
        "fact_comparison": "Evidence chain",
        "fact": "Fact",
        "comparison": "Comparison",
        "possible_cause": "Possible cause",
        "implication": "Investment implication",
        "price_benchmark": "Price vs benchmark",
        "benchmark_note": "Indexed to 100 at the first common observation.",
        "annual": "Annual",
        "metric": "Metric",
        "earnings_quality": "Earnings quality",
        "peer_method": "Curated industry peers when available; otherwise liquid same-market references. Median excludes missing values.",
        "load_peers": "Load peer comparison",
        "valuation_note": "Trailing P/E uses realized earnings; forward P/E relies on estimates. A lower forward multiple embeds earnings-growth expectations.",
        "risk_matrix": "Risk matrix",
        "catalysts": "Catalysts to monitor",
        "falsifiers": "What would weaken the thesis",
        "headline_only": "Headline-only analysis",
        "news_scope": "FinSight has not read article bodies unless a full-text source is explicitly shown.",
        "source": "Source",
        "date": "Date",
        "category": "Category",
        "confidence": "Analysis confidence",
        "missing_fields": "Missing fields",
        "latest_financial_period": "Latest financial period",
        "news_period": "News coverage",
        "limitations": "Free-source limitations",
        "export_markdown": "Export Markdown",
        "feedback": "Was this report useful?",
        "useful": "Useful",
        "not_useful": "Not useful",
        "feedback_thanks": "Thank you. Feedback is stored only in this session.",
        "add_watchlist": "Add to watchlist",
        "share": "Share URL",
        "share_ready": "The canonical stock URL is shown below.",
        "unavailable": "Unavailable",
        "no_news": "No recent headlines were returned by the free provider.",
        "loading_price": "Fetching price history",
        "loading_financials": "Fetching financial statements",
        "loading_peers": "Preparing comparisons",
        "loading_analysis": "Building deterministic analysis",
        "data_error": "FinSight could not load usable price data. Check the listing or try again later.",
        "search_error": "No validated security was found. Try a full company name or exchange-formatted ticker.",
        "search_help": "Type at least 1–2 characters; use ↑/↓ and Enter in the suggestion list. Recent searches remain available in this session.",
        "disclaimer": "Educational research only. Not financial advice or a personalized buy, sell, sizing or timing recommendation.",
        "company_profile": "Company profile",
        "business_description": "Business description",
        "original_provider_text": "Original provider description",
        "provider_text_note": "Provider descriptions may be English. FinSight does not machine-translate them as verified facts; the localized research summary below is generated from structured metrics.",
        "report_version": "Report version",
        "recent_reports": "Recent reports",
        "no_recent": "No report generated in this session yet.",
    },
    "zh": {
        "product_value": "几分钟内完成一只股票的结构化研究。",
        "product_detail": "先找到正确上市主体，再核对财务、估值与风险，并查看每项结论背后的数据依据。",
        "search_label": "搜索公司、别名、拼音或股票代码",
        "search_placeholder": "试试 601138、工业富联、腾讯、Apple 或 1155.KL",
        "start_analysis": "开始分析",
        "market": "市场",
        "period": "价格周期",
        "all_markets": "全部市场",
        "recent_popular": "热门研究入口",
        "how_to_use": "三步完成更理性的研究",
        "how_1": "1 · 先确认上市主体",
        "how_1_body": "可输入中文名、英文名、别名、拼音或代码；分析前先核对公司、交易所和币种。",
        "how_2": "2 · 先看风险，再看收益",
        "how_2_body": "区分资产负债表风险与市场价格风险。公司财务稳健，不代表股价波动一定较低。",
        "how_3": "3 · 决策前再次验证",
        "how_3_body": "核对财务期、数据完整度、同行中位数和数据源限制。本工具不了解你的实际持仓。",
        "market_overview": "市场概览",
        "popular_now": "热门股票",
        "unusual_activity": "异常波动",
        "today_focus": "今日研究焦点",
        "not_recommendation": "研究起点 · 不代表买入推荐",
        "analyze": "立即分析",
        "about": "关于",
        "watchlist": "关注列表",
        "theme": "主题",
        "language": "语言",
        "system": "跟随系统",
        "light": "浅色",
        "dark": "深色",
        "investment_snapshot": "投资速览",
        "financial_trends": "财务趋势",
        "peer_comparison": "同行比较",
        "valuation": "估值",
        "risk": "风险",
        "news": "新闻",
        "data_sources": "数据与来源",
        "current_price": "当前价格",
        "daily_change": "今日涨跌",
        "report_time": "报告时间",
        "data_time": "数据时间",
        "completeness": "数据完整度",
        "high_risk": "高风险",
        "moderate_risk": "中等风险",
        "low_risk": "低风险",
        "risk_context": "综合标签基于历史波动、最大回撤与可用基本面；它不是亏损概率。",
        "thesis": "一句话投资结论",
        "strongest_evidence": "最强正面证据",
        "biggest_concern": "最大关注点",
        "next_validation": "下一项验证指标",
        "business_quality": "经营质量",
        "growth_profitability": "增长与盈利",
        "balance_cashflow": "资产负债与现金流",
        "valuation_market_risk": "估值与市场风险",
        "score_disclaimer": "四项独立筛选评分均显示依据和缺失字段；它们不是概率，也不构成投资建议。",
        "fact_comparison": "证据链",
        "fact": "事实",
        "comparison": "比较",
        "possible_cause": "可能原因",
        "implication": "投资含义",
        "price_benchmark": "股价与基准比较",
        "benchmark_note": "按首个共同交易日归一化为 100。",
        "annual": "年度",
        "metric": "指标",
        "earnings_quality": "盈利质量",
        "peer_method": "优先采用预设行业同行；无可用行业组时使用同市场高流动性参考。中位数忽略缺失值。",
        "load_peers": "加载同行比较",
        "valuation_note": "历史市盈率使用已实现盈利；预期市盈率依赖市场预测。较低的预期市盈率通常包含盈利增长预期。",
        "risk_matrix": "风险矩阵",
        "catalysts": "需要跟踪的催化因素",
        "falsifiers": "可能削弱结论的条件",
        "headline_only": "仅分析新闻标题",
        "news_scope": "除非明确显示全文来源，否则 FinSight 不会声称已经阅读新闻正文。",
        "source": "来源",
        "date": "日期",
        "category": "类别",
        "confidence": "分析置信度",
        "missing_fields": "缺失字段",
        "latest_financial_period": "最新财务期",
        "news_period": "新闻覆盖期",
        "limitations": "免费数据源限制",
        "export_markdown": "导出 Markdown",
        "feedback": "这份报告是否有帮助？",
        "useful": "有帮助",
        "not_useful": "没有帮助",
        "feedback_thanks": "感谢反馈。当前反馈仅保存在本次会话中。",
        "add_watchlist": "加入关注",
        "share": "分享网址",
        "share_ready": "下方为这只股票的规范页面网址。",
        "unavailable": "暂无数据",
        "no_news": "免费数据源未返回近期新闻标题。",
        "loading_price": "正在获取价格数据",
        "loading_financials": "正在获取财务数据",
        "loading_peers": "正在准备同行与基准比较",
        "loading_analysis": "正在生成确定性分析",
        "data_error": "FinSight 暂时无法取得可用价格数据，请核对上市代码或稍后重试。",
        "search_error": "未找到经过验证的股票，请尝试完整公司名称或带交易所后缀的代码。",
        "search_help": "输入 1–2 个字符即可筛选；可使用 ↑/↓ 和 Enter 选择。最近搜索会保留在当前会话中。",
        "disclaimer": "仅供教育研究，不构成投资建议，也不提供个性化买卖、仓位或时点指令。",
        "company_profile": "公司资料",
        "business_description": "业务说明",
        "original_provider_text": "数据源原始公司描述",
        "provider_text_note": "数据源的原始公司简介可能为英文。FinSight 不把机器翻译后的描述当作已核实事实；下方本地化研究结论来自结构化指标。",
        "report_version": "报告版本",
        "recent_reports": "最近报告",
        "no_recent": "本次会话尚未生成报告。",
    },
}


TERM_ZH = {
    "Technology": "信息技术",
    "Communication Equipment": "通信设备",
    "Electronic Components": "电子元件",
    "Consumer Defensive": "日常消费",
    "Financial Services": "金融服务",
    "Industrials": "工业",
    "Healthcare": "医疗健康",
    "Energy": "能源",
    "Basic Materials": "基础材料",
    "Communication Services": "通信服务",
    "Utilities": "公用事业",
    "Real Estate": "房地产",
    "United States": "美国",
    "China": "中国",
    "Hong Kong": "中国香港",
    "Malaysia": "马来西亚",
    "Singapore": "新加坡",
    "SHH": "上海证券交易所",
    "SSE": "上海证券交易所",
    "SZSE": "深圳证券交易所",
    "NMS": "纳斯达克全球精选市场",
    "NYQ": "纽约证券交易所",
    "HKG": "香港交易所",
    "KLS": "马来西亚交易所",
    "SES": "新加坡交易所",
}


def t(language: str, key: str) -> str:
    selected = language if language in COPY else "en"
    return COPY[selected].get(key, COPY["en"].get(key, key))


def localize_term(value: Any, language: str) -> str:
    if value in (None, "", "N/A"):
        return t(language, "unavailable")
    rendered = str(value)
    return TERM_ZH.get(rendered, rendered) if language == "zh" else rendered


def format_number(value: Any, language: str = "en", decimals: int = 1) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return t(language, "unavailable")
    if not math.isfinite(number):
        return t(language, "unavailable")
    sign = "−" if number < 0 else ""
    absolute = abs(number)
    if language == "zh":
        if absolute >= 1e12:
            return f"{sign}{absolute / 1e12:.{decimals}f} 万亿"
        if absolute >= 1e8:
            return f"{sign}{absolute / 1e8:.{decimals}f} 亿元"
        if absolute >= 1e4:
            return f"{sign}{absolute / 1e4:.{decimals}f} 万"
    else:
        for threshold, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
            if absolute >= threshold:
                return f"{sign}{absolute / threshold:.{decimals}f}{suffix}"
    return f"{number:,.{decimals}f}"


def format_money(value: Any, currency: str | None, language: str = "en") -> str:
    formatted = format_number(value, language)
    return formatted if formatted == t(language, "unavailable") else f"{currency or ''} {formatted}".strip()


def format_percent(value: Any, language: str = "en", decimals: int = 1, *, signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return t(language, "unavailable")
    if not math.isfinite(number):
        return t(language, "unavailable")
    prefix = "+" if signed and number > 0 else ""
    return f"{prefix}{number * 100:.{decimals}f}%"


def format_date(value: Any, language: str = "en") -> str:
    if value in (None, ""):
        return t(language, "unavailable")
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y年%m月%d日") if language == "zh" else value.strftime("%d %b %Y")
    return str(value)
