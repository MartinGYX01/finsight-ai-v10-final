"""Methodology, privacy and limitations for FinSight AI."""

from __future__ import annotations

import streamlit as st

from modules.design_system import apply_design, initialize_preferences
from modules.product_i18n import t


st.set_page_config(page_title="About · FinSight AI", page_icon=":material/info:", layout="centered")
language, theme = initialize_preferences()
apply_design(theme)
st.page_link("app.py", label="← 返回研究首页" if language == "zh" else "← Back to research")

if language == "zh":
    st.title("关于 FinSight AI")
    st.markdown("""
FinSight AI 是一个面向学习者与自主研究者的证据型股票研究工作区。产品目标不是预测价格，也不是替用户作出交易决定，而是帮助用户更快完成四件事：确认正确上市主体、核对财务事实、区分不同类型的风险、追溯结论的数据依据。

### 正确使用方式

1. 先确认公司、交易所、币种和财务期。
2. 先读综合风险，并分别查看资产负债表风险和市场价格风险。
3. 比较多年财务趋势、同行中位数和市场基准。
4. 对任何“可能原因”回到公司公告或财报验证。
5. 结合自己的投资期限、分散程度和风险承受能力咨询合资格专业人士。

### 数据与 AI

价格、公司资料、财务报表和新闻标题来自页面“数据与来源”中列出的渠道。全球市场使用可失败降级的公开 HTTP 数据端点；A 股优先使用中国市场价格渠道，并可在配置后使用 Tushare。每个渠道会先规范化为同一结构，所有比率和评分均由确定性 Python 函数计算。只有在配置 OpenAI 密钥时，AI 才会对已经验证的结构化事实进行一次解释；AI 不负责计算财务比率，也不能覆盖原始数据。

### 搜索与隐私

搜索首先使用本地证券主数据和确定性排名，再使用公开行情搜索补充。地区推荐优先使用浏览器时区和语言；仅在无法判断时临时查询 IP 所属国家或地区，原始 IP 不写入报告、关注列表或搜索历史。

### 重要限制

免费数据可能延迟、缺失、修订或采用不同会计口径。新闻默认只分析标题；未获取正文时不会声称分析了全文。同行组为研究起点，不保证业务完全可比。评分是透明筛选工具，不是违约概率、亏损概率或买卖信号。

**本平台仅供教育和信息参考，不构成投资建议，也不提供个性化买卖、仓位或时点指令。**
""")
else:
    st.title("About FinSight AI")
    st.markdown("""
FinSight AI is an evidence-led equity-research workspace for learners and self-directed researchers. It does not predict prices or make decisions for users. Its purpose is to help people confirm the correct listing, inspect financial facts, separate different kinds of risk, and trace conclusions to their supporting data.

### A disciplined workflow

1. Confirm the company, exchange, currency and fiscal period.
2. Read composite risk first, then separate balance-sheet and market-price risk.
3. Compare multi-year trends, peer medians and the relevant benchmark.
4. Verify every possible cause against company filings or announcements.
5. Consider your time horizon, diversification and risk capacity with a qualified professional.

### Data and AI

Price, profile, statement and headline providers are listed in each report. Global markets use public HTTP endpoints with graceful degradation; China A-shares use a China-market price channel and optional Tushare when configured. Provider output is normalized before deterministic Python functions calculate ratios and scores. When an OpenAI key is configured, the model is called once to explain already-verified structured facts; it does not calculate ratios or override source data.

### Search and privacy

Search uses the local security master and deterministic ranking first, then a public market-data lookup. Regional suggestions prefer browser timezone and locale. A country-level IP lookup is used only when local context is inconclusive; raw IP addresses are not written to reports, watchlists or search history.

### Important limitations

Free data can be delayed, incomplete, revised or based on non-comparable accounting definitions. News analysis is headline-only unless full text is explicitly available. Peer sets are research starting points, not proof of perfect business comparability. Scores are transparent screens—not default probabilities, loss probabilities or trading signals.

**Educational research only. Not financial advice or a personalized buy, sell, sizing or timing recommendation.**
""")

st.caption(f"FinSight AI {t(language, 'report_version')} V10.1 Cloud Safe")
