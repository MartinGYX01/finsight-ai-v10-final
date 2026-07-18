"""Evidence-led bilingual report content assembled from verified calculations."""

from __future__ import annotations

from typing import Any, Mapping

import pandas as pd

from modules.product_i18n import format_money, format_percent, t
from modules.research_engine import cagr, safe_number


def _latest(trends: pd.DataFrame, key: str) -> float | None:
    if trends is None or trends.empty or key not in trends:
        return None
    return safe_number(trends[key].iloc[-1])


def build_snapshot_content(
    language: str,
    company: str,
    trends: pd.DataFrame,
    profile: Mapping[str, Any],
    price: Mapping[str, Any],
    risk: Mapping[str, Any],
) -> dict[str, str]:
    revenue_growth = cagr(trends["revenue"]) if trends is not None and not trends.empty and "revenue" in trends else None
    margin = _latest(trends, "net_margin")
    roe = _latest(trends, "roe")
    conversion = _latest(trends, "ocf_to_net_income")
    volatility = safe_number(price.get("annualized_volatility"))
    drawdown = safe_number(price.get("maximum_drawdown"))
    trailing_pe = safe_number(profile.get("trailing_pe"))
    forward_pe = safe_number(profile.get("forward_pe"))

    if language == "zh":
        strengths = []
        if revenue_growth is not None:
            strengths.append(f"多年营收复合增长率为 {format_percent(revenue_growth, 'zh')}" )
        if roe is not None:
            strengths.append(f"最新 ROE 为 {format_percent(roe, 'zh')}" )
        if margin is not None:
            strengths.append(f"最新净利润率为 {format_percent(margin, 'zh')}" )
        strength = "；".join(strengths[:2]) or "现有免费数据不足以确认明确的经营优势"

        concerns = []
        if conversion is not None and conversion < .7:
            concerns.append(f"经营现金流/净利润仅 {conversion:.2f} 倍")
        if volatility is not None and volatility >= .4:
            concerns.append(f"年化波动率达到 {format_percent(volatility, 'zh')}" )
        if drawdown is not None and drawdown <= -.3:
            concerns.append(f"最大回撤为 {format_percent(drawdown, 'zh')}" )
        concern = "；".join(concerns[:2]) or "仍需核对估值、现金流和最新披露"

        valuation = ""
        if trailing_pe is not None and forward_pe is not None:
            valuation = f"历史市盈率 {trailing_pe:.1f} 倍、预期市盈率 {forward_pe:.1f} 倍，预期盈利兑现是估值判断的关键。"
        thesis = f"{company} 的现有数据表明：{strength}；但{concern}。{valuation}综合标签为{risk['label']}风险，其中资产负债表风险为{risk['balance_sheet_risk']}、市场价格风险为{risk['market_price_risk']}。"
        next_metric = "下一期经营现金流、利润率和收入增长是否同向改善"
        if trailing_pe is not None and forward_pe is not None and forward_pe < trailing_pe * .75:
            next_metric = "预期盈利增长能否兑现，以及估值相对同行是否仍合理"
    else:
        strengths = []
        if revenue_growth is not None:
            strengths.append(f"multi-year revenue CAGR is {format_percent(revenue_growth)}")
        if roe is not None:
            strengths.append(f"latest ROE is {format_percent(roe)}")
        if margin is not None:
            strengths.append(f"latest net margin is {format_percent(margin)}")
        strength = "; ".join(strengths[:2]) or "the free dataset is insufficient to confirm a clear operating strength"
        concerns = []
        if conversion is not None and conversion < .7:
            concerns.append(f"OCF / net income is only {conversion:.2f}x")
        if volatility is not None and volatility >= .4:
            concerns.append(f"annualized volatility is {format_percent(volatility)}")
        if drawdown is not None and drawdown <= -.3:
            concerns.append(f"maximum drawdown is {format_percent(drawdown)}")
        concern = "; ".join(concerns[:2]) or "valuation, cash flow and the latest filing still need verification"
        valuation = f" Trailing P/E is {trailing_pe:.1f}x versus forward P/E {forward_pe:.1f}x, so forecast delivery is central to valuation." if trailing_pe is not None and forward_pe is not None else ""
        thesis = f"Available data for {company} show that {strength}, but {concern}.{valuation} The composite label is {risk['label']} risk: balance-sheet risk is {risk['balance_sheet_risk']} while market-price risk is {risk['market_price_risk']}."
        next_metric = "whether operating cash flow, margins and revenue growth improve together in the next report"
        if trailing_pe is not None and forward_pe is not None and forward_pe < trailing_pe * .75:
            next_metric = "whether forecast earnings are delivered and valuation remains reasonable versus peers"

    return {
        "thesis": thesis,
        "strongest": strength,
        "concern": concern,
        "next_validation": next_metric,
    }


def build_catalysts_and_falsifiers(language: str, trends: pd.DataFrame, profile: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    growth = cagr(trends["revenue"]) if trends is not None and not trends.empty and "revenue" in trends else None
    margin = _latest(trends, "net_margin")
    conversion = _latest(trends, "ocf_to_net_income")
    forward_pe = safe_number(profile.get("forward_pe"))
    if language == "zh":
        catalysts = [
            "下一期披露中，收入增长继续为正且净利润率不下降。",
            "经营现金流增长快于或接近净利润增长。",
            "同行中位数比较显示盈利能力或资本回报保持优势。",
        ]
        falsifiers = [
            "收入增长放缓，同时利润率连续下降。",
            "经营现金流持续显著低于同期净利润。",
            "实际盈利未兑现，而估值仍明显高于同行。",
        ]
    else:
        catalysts = [
            "The next filing sustains positive revenue growth without margin deterioration.",
            "Operating cash flow grows in line with or faster than net income.",
            "Peer comparison confirms an advantage in profitability or returns on capital.",
        ]
        falsifiers = [
            "Revenue slows while margins decline for consecutive periods.",
            "Operating cash flow remains materially below same-period net income.",
            "Realized earnings miss expectations while valuation remains above peers.",
        ]
    if growth is None:
        catalysts[0] = ("取得至少三个可比年度的收入数据。" if language == "zh" else "Obtain at least three comparable annual revenue observations.")
    if conversion is None:
        catalysts[1] = ("取得与净利润同期间的经营现金流数据。" if language == "zh" else "Obtain operating cash flow from the same fiscal period as net income.")
    if forward_pe is None:
        falsifiers[2] = ("缺少预期估值数据，无法验证市场增长预期。" if language == "zh" else "Forward valuation is unavailable, so embedded growth expectations cannot be tested.")
    return catalysts, falsifiers


def report_markdown(
    *,
    language: str,
    company: str,
    symbol: str,
    exchange: str,
    profile: Mapping[str, Any],
    trends: pd.DataFrame,
    price: Mapping[str, Any],
    risk: Mapping[str, Any],
    snapshot: Mapping[str, str],
    quality: Mapping[str, Any],
    sources: list[str],
    generated_at: str,
) -> str:
    currency = profile.get("currency")
    latest_revenue = _latest(trends, "revenue")
    latest_income = _latest(trends, "net_income")
    latest_ocf = _latest(trends, "ocf")
    if language == "zh":
        return f"""# FinSight AI 研究报告：{company}

**股票代码：** {symbol}  
**交易所：** {exchange}  
**报告时间：** {generated_at}  
**报告版本：** V10.1 Cloud Safe  
**数据完整度：** {quality.get('completeness', 0)}%

## 投资速览

**风险：{risk['label']}（{risk['score']}/100）**  
{snapshot['thesis']}

- 最强正面证据：{snapshot['strongest']}
- 最大关注点：{snapshot['concern']}
- 下一项验证指标：{snapshot['next_validation']}

## 最新财务事实

- 营业收入：{format_money(latest_revenue, currency, 'zh')}
- 净利润：{format_money(latest_income, currency, 'zh')}
- 经营现金流：{format_money(latest_ocf, currency, 'zh')}
- 区间收益率：{format_percent(price.get('period_return'), 'zh', signed=True)}
- 年化波动率：{format_percent(price.get('annualized_volatility'), 'zh')}
- 最大回撤：{format_percent(price.get('maximum_drawdown'), 'zh')}

## 数据与来源

- 数据来源：{', '.join(sources)}
- 最新财务期：{quality.get('latest_financial_period') or '暂无数据'}
- 缺失字段：{', '.join(quality.get('missing_fields') or []) or '无关键缺失'}
- 分析置信度：{quality.get('confidence')}
- 限制：{quality.get('limitations')}

## 免责声明

{t('zh', 'disclaimer')}
"""
    return f"""# FinSight AI research report: {company}

**Ticker:** {symbol}  
**Exchange:** {exchange}  
**Report time:** {generated_at}  
**Report version:** V10.1 Cloud Safe  
**Data completeness:** {quality.get('completeness', 0)}%

## Investment snapshot

**Risk: {risk['label']} ({risk['score']}/100)**  
{snapshot['thesis']}

- Strongest evidence: {snapshot['strongest']}
- Biggest concern: {snapshot['concern']}
- Next validation: {snapshot['next_validation']}

## Latest financial facts

- Revenue: {format_money(latest_revenue, currency, 'en')}
- Net income: {format_money(latest_income, currency, 'en')}
- Operating cash flow: {format_money(latest_ocf, currency, 'en')}
- Period return: {format_percent(price.get('period_return'), 'en', signed=True)}
- Annualized volatility: {format_percent(price.get('annualized_volatility'), 'en')}
- Maximum drawdown: {format_percent(price.get('maximum_drawdown'), 'en')}

## Data and sources

- Sources: {', '.join(sources)}
- Latest financial period: {quality.get('latest_financial_period') or 'Unavailable'}
- Missing fields: {', '.join(quality.get('missing_fields') or []) or 'No critical fields missing'}
- Confidence: {quality.get('confidence')}
- Limitations: {quality.get('limitations')}

## Disclaimer

{t('en', 'disclaimer')}
"""
