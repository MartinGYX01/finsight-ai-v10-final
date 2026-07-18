# FinSight AI V10.1 Cloud Safe

FinSight AI is a bilingual, evidence-led Streamlit equity-research workspace.
It helps users resolve the correct global listing, inspect multi-year financial
facts, separate balance-sheet risk from market-price risk, compare a stock with
peers and a benchmark, and trace every important conclusion to source fields.

> Educational research only. FinSight does not provide personalized buy, sell,
> position-size or timing instructions.

## What changed in V10

- Search-first homepage with a compact animated market scene rather than a
  decorative full-screen hero.
- Unified security master for company names, Chinese names, aliases, pinyin,
  partial codes and Yahoo-formatted symbols.
- Local deterministic ranking first, remote market-data search second.
- Correct A-share localization: Chinese interface shows Chinese company name,
  six-digit code and Chinese exchange; English uses the formal English name,
  Yahoo symbol and English exchange.
- Fixed the China profile fallback path that previously contained unreachable
  code.
- Sequential, channel-level data loading with cache-friendly normalized output
  to avoid provider request bursts.
- Annual statement normalization and deterministic calculations when a
  configured provider supplies the required fields; otherwise the interface
  marks them unavailable.
- Four independent screening scorecards with formula and missing-field details.
- Composite risk that explicitly distinguishes balance-sheet risk from
  market-price risk.
- Fact → comparison → possible cause → implication evidence chains.
- Lazy peer comparison with a peer median and market-specific benchmark chart.
- Headline deduplication, category, source, date and headline-only disclosure.
- Visible completeness, confidence, financial period, sources and free-data
  limitations.
- Optional one-call OpenAI explanation over verified structured data. Python,
  not the model, calculates all ratios and scores.
- Markdown export, session watchlist, recent reports, canonical URL parameters
  and report feedback.

## Project structure

```text
app.py                         # Small application orchestrator
data/security_master.csv       # Bundled canonical security master
modules/
  security_master.py           # Local ranking + provider fallback
  data_pipeline.py             # Channel orchestration and degradation
  data_fetcher.py              # Yahoo and normalized statement access
  china_data.py                # Tushare/Eastmoney A-share channels
  research_engine.py           # Deterministic ratios, scores and checks
  report_content.py            # Bilingual evidence-led narrative
  ai_explainer.py              # Optional single AI call
  product_i18n.py              # Central copy, terms and locale formatting
  design_system.py             # One CSS/token source
  home_page.py                 # Search-first homepage
  report_page.py               # Progressive report interface
pages/about.py                 # Method, privacy and limitations
tests/                         # Search and calculation unit tests
```

Legacy V7–V9 UI and long-template modules were removed after their required
behavior was replaced by the smaller V10 modules above.

## Search architecture

Each master record includes canonical ID, provider symbol, raw symbol,
Chinese/English names, exchange names, MIC, country, market, currency, aliases,
search tokens, pinyin, source and update date.

Ranking order:

1. exact symbol;
2. exact company name;
3. exact alias;
4. symbol prefix;
5. name/alias prefix;
6. token or pinyin match;
7. typo-tolerant fuzzy match;
8. popularity as a tie-breaker.

When local search is insufficient, FinSight queries Yahoo's public symbol
search and validates the listing type. If both deterministic layers fail and an
OpenAI key exists, a semantic resolver may propose one ticker; the proposal is
accepted only after local or provider validation. Numeric market rules infer `.SS`, `.SZ`,
`.BJ`, `.HK`, `.KL` or `.SI` only where the selected market makes the meaning
unambiguous.

## Data and degradation

- Global price, compact profile and headlines: Yahoo Finance public JSON
  endpoints through Python's standard HTTP client. The deployment deliberately
  avoids `yfinance`/`curl_cffi` native networking on Community Cloud.
- Annual statement fields remain unavailable unless a configured provider
  supplies them; missing values are shown as unavailable rather than invented.
- China A-share fallback: optional Tushare token, then Eastmoney for selected
  price/profile fields.
- A failed profile, news or statement channel does not hide valid price data.
- Search master, market brief, stock bundle, benchmark, peers and AI note use
  TTL caches at the Streamlit layer.
- Free providers can be delayed, incomplete, revised or temporarily unavailable.

## Optional AI configuration

Copy `.env.example` to `.env` for local work, or use Streamlit Community Cloud
secrets. Never commit either file.

```dotenv
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-5.5
TUSHARE_TOKEN=...
```

Without an OpenAI key the deterministic report remains fully usable. With a
key, the configured model is called once per cached report payload and may only
explain supplied data.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open `http://localhost:8501`.

## Test

```bash
python3 -m compileall -q app.py modules pages tests
python3 -m unittest discover -s tests -v
```

The test suite covers the required multilingual aliases and codes, typo and
empty-query behavior, local-search latency, same-period cash conversion,
composite risk, contradiction detection, score transparency and data quality.

## Deploy to Streamlit Community Cloud

1. Put `app.py`, `requirements.txt`, `data/`, `modules/` and `pages/` at the
   repository root.
2. Confirm `.env` and `.streamlit/secrets.toml` are not committed.
3. In Streamlit Community Cloud choose the repository, `main` branch and
   `app.py` entry point.
4. Add optional secrets in the app settings.
5. Reboot after changing dependencies or secrets.

The bundled `data/security_master.csv` must be committed. `.gitignore` excludes
only generated `data/cache/` and `data/exports/` folders.

## Typography and third-party design

The CSS uses system-installed Inter and Noto Sans SC when present and falls back
to native UI/CJK fonts. No font files, stock images, page templates or assets
from other research products are redistributed. See
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
