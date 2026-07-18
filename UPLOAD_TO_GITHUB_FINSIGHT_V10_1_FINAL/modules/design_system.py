"""One centralized visual system for the Streamlit interface."""

from __future__ import annotations

import html
import random

import streamlit as st


CSS = r"""
<style>
:root {
  --bg:#f5f6f3; --surface:#ffffff; --surface-2:#eef1ed; --ink:#101722;
  --text:#263244; --muted:#5f6b7a; --line:#d9ded8; --accent:#176b5b;
  --accent-soft:#e2f1ec; --positive:#0c7a50; --negative:#c63c48;
  --warning:#a06000; --risk:#b4232e; --shadow:0 12px 32px rgba(25,35,32,.08);
  --radius:16px; --content:1220px;
}
[data-theme="dark"] {
  --bg:#0b0f14; --surface:#121820; --surface-2:#19212b; --ink:#f3f6f8;
  --text:#d8dfe7; --muted:#99a6b5; --line:#2a3541; --accent:#58bca5;
  --accent-soft:#16382f; --positive:#43c590; --negative:#ff6b73;
  --warning:#e4ad58; --risk:#ff747c; --shadow:0 14px 38px rgba(0,0,0,.25);
}
@media (prefers-color-scheme:dark) {
  [data-theme="system"] {
    --bg:#0b0f14; --surface:#121820; --surface-2:#19212b; --ink:#f3f6f8;
    --text:#d8dfe7; --muted:#99a6b5; --line:#2a3541; --accent:#58bca5;
    --accent-soft:#16382f; --positive:#43c590; --negative:#ff6b73;
    --warning:#e4ad58; --risk:#ff747c; --shadow:0 14px 38px rgba(0,0,0,.25);
  }
}
html{scroll-behavior:smooth;overflow-x:hidden}
*,*::before,*::after{box-sizing:border-box}
body,.stApp{background:var(--bg)!important;color:var(--text)!important;font-family:Inter,"Noto Sans SC","PingFang SC","Microsoft YaHei",-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
[data-testid="stHeader"],[data-testid="stToolbar"],#MainMenu,footer{display:none!important}
.block-container{max-width:var(--content);padding:1.1rem 1.4rem 4rem}
h1,h2,h3{color:var(--ink)!important;letter-spacing:-.025em}
p,li,label,[data-testid="stCaptionContainer"]{color:var(--text)}
code,.ticker,.metric-value,[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums}
.fs-topbar{display:flex;align-items:center;justify-content:space-between;gap:1rem;padding:.2rem 0 .8rem;border-bottom:1px solid var(--line)}
.fs-brand{display:flex;align-items:center;gap:.65rem;color:var(--ink);font-weight:760;letter-spacing:-.03em;font-size:1.12rem}
.fs-mark{position:relative;width:28px;height:28px;border:1px solid var(--line);border-radius:9px;background:var(--surface);overflow:hidden}
.fs-mark::before,.fs-mark::after{content:"";position:absolute;bottom:6px;width:3px;border-radius:2px;background:var(--positive)}
.fs-mark::before{height:14px;left:8px;box-shadow:6px 4px 0 var(--negative),12px -3px 0 var(--positive)}
.fs-mark::after{width:18px;height:1px;left:5px;bottom:5px;background:var(--line)}
.fs-wordmark-sub{font-size:.68rem;color:var(--muted);font-weight:560;letter-spacing:.04em;text-transform:uppercase}
.fs-hero{position:relative;overflow:hidden;margin:1.25rem 0 1rem;padding:clamp(1.5rem,3.5vw,2.7rem);border:1px solid var(--line);border-radius:22px;background:var(--surface);box-shadow:var(--shadow)}
.fs-hero-copy{position:relative;z-index:2;max-width:720px}
.fs-kline{position:absolute;inset:0 0 0 54%;opacity:.52;mask-image:linear-gradient(90deg,transparent,#000 30%,#000);pointer-events:none}
.fs-kline-grid{position:absolute;inset:0;background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:44px 38px;opacity:.28}
.candle{position:absolute;bottom:var(--bottom);left:var(--left);width:5px;height:var(--h);background:var(--color);border-radius:2px;animation:klineFloat var(--dur) ease-in-out infinite alternate;animation-delay:var(--delay)}
.candle::before{content:"";position:absolute;width:1px;height:calc(var(--h) + 18px);top:-9px;left:2px;background:var(--color);opacity:.75}
@keyframes klineFloat{to{transform:translateY(-7px);opacity:.75}}
.eyebrow{color:var(--accent);font-size:.74rem;font-weight:720;letter-spacing:.08em;text-transform:uppercase}
.fs-hero h1{margin:.35rem 0 .55rem;font-size:clamp(2rem,4.2vw,4rem);line-height:1.02}
.fs-hero p{max-width:670px;margin:0;font-size:clamp(.98rem,1.25vw,1.12rem);line-height:1.65;color:var(--muted)}
.fs-section{margin-top:1.55rem;padding-top:.25rem}
.fs-section-head{display:flex;align-items:end;justify-content:space-between;gap:1rem;margin:0 0 .75rem}
.fs-section-head h2,.fs-section-head h3{margin:0}
.fs-section-head p{margin:0;color:var(--muted);font-size:.82rem}
.fs-card{height:100%;padding:1rem;border:1px solid var(--line);border-radius:var(--radius);background:var(--surface)}
.fs-card h3,.fs-card h4{margin:.05rem 0 .45rem;color:var(--ink)}
.fs-card p{margin:.15rem 0;color:var(--muted);line-height:1.55}
.fs-kpi{padding:.9rem 1rem;border-left:3px solid var(--accent);background:var(--surface);border-radius:0 12px 12px 0}
.fs-kpi .label{font-size:.74rem;color:var(--muted);font-weight:650}
.fs-kpi .value{margin-top:.25rem;color:var(--ink);font-size:1.28rem;font-weight:720;font-variant-numeric:tabular-nums}
.risk-banner{display:grid;grid-template-columns:auto 1fr;gap:1rem;align-items:center;padding:1rem 1.1rem;border:1px solid color-mix(in srgb,var(--risk),transparent 55%);border-left:5px solid var(--risk);border-radius:var(--radius);background:color-mix(in srgb,var(--risk),transparent 92%)}
.risk-badge{display:inline-flex;align-items:center;gap:.4rem;padding:.55rem .72rem;border-radius:10px;background:var(--risk);color:white;font-size:.86rem;font-weight:800;letter-spacing:.045em;white-space:nowrap}
.risk-banner strong{color:var(--ink)}
.score{height:100%;padding:1rem;border:1px solid var(--line);border-radius:var(--radius);background:var(--surface)}
.score-top{display:flex;justify-content:space-between;gap:.5rem;align-items:start}
.score-num{font-size:1.45rem;font-weight:760;color:var(--ink);font-variant-numeric:tabular-nums}
.score small{display:block;color:var(--muted);line-height:1.45;margin-top:.45rem}
.chain{padding:.9rem 1rem;border:1px solid var(--line);border-radius:13px;background:var(--surface);margin:.55rem 0}
.chain-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:.75rem}
.chain-grid b{display:block;color:var(--accent);font-size:.72rem;margin-bottom:.25rem}
.metric-positive{color:var(--positive)!important}.metric-negative{color:var(--negative)!important}.metric-warning{color:var(--warning)!important}
[data-testid="stMetric"]{background:var(--surface);border:1px solid var(--line);padding:.75rem .9rem;border-radius:13px}
[data-testid="stMetricLabel"]{color:var(--muted)!important}
[data-testid="stMetricValue"]{color:var(--ink)!important;font-size:1.32rem!important}
[data-testid="stTabs"] [data-baseweb="tab-list"]{gap:.1rem;border-bottom:1px solid var(--line);overflow-x:auto}
[data-testid="stTabs"] button{color:var(--muted);font-weight:650;white-space:nowrap}
[data-testid="stTabs"] button[aria-selected="true"]{color:var(--ink)}
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"] button{border-radius:10px!important;min-height:42px;font-weight:680;border:1px solid var(--line);transition:transform .16s ease,border-color .16s ease}
.stButton>button:hover,.stDownloadButton>button:hover{transform:translateY(-1px);border-color:var(--accent)}
[data-testid="stFormSubmitButton"] button[kind="primary"],.stButton>button[kind="primary"]{background:var(--ink)!important;color:var(--bg)!important;border-color:var(--ink)!important}
[data-baseweb="select"]>div,[data-testid="stTextInput"] input{background:var(--surface)!important;color:var(--ink)!important;border-color:var(--line)!important;min-height:44px}
[data-testid="stExpander"]{border:1px solid var(--line)!important;border-radius:12px!important;background:var(--surface)}
.quality-strip{display:flex;gap:1rem;flex-wrap:wrap;padding:.8rem 1rem;border:1px solid var(--line);border-radius:12px;background:var(--surface-2);font-size:.78rem;color:var(--muted)}
.quality-strip b{color:var(--ink)}
.footer-note{margin-top:2.5rem;padding-top:1rem;border-top:1px solid var(--line);color:var(--muted);font-size:.76rem}
@media(max-width:800px){.block-container{padding:.75rem .85rem 5rem}.fs-kline{inset:42% 0 0 25%;opacity:.28}.fs-hero{padding:1.3rem}.fs-topbar{align-items:flex-start}.chain-grid{grid-template-columns:1fr}.risk-banner{grid-template-columns:1fr}.fs-section-head{align-items:start;flex-direction:column}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}.candle,*{animation:none!important;transition:none!important}}
</style>
"""


def initialize_preferences() -> tuple[str, str]:
    query_language = str(st.query_params.get("lang") or "")
    query_theme = str(st.query_params.get("theme") or "")
    if "language" not in st.session_state:
        locale = str(getattr(st.context, "locale", "") or "")
        st.session_state.language = query_language if query_language in {"en", "zh"} else "zh" if locale.startswith("zh") else "en"
    if "theme" not in st.session_state:
        st.session_state.theme = query_theme if query_theme in {"system", "light", "dark"} else "system"
    return st.session_state.language, st.session_state.theme


def apply_design(theme: str) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    dark_tokens = """
      --bg:#0b0f14; --surface:#121820; --surface-2:#19212b; --ink:#f3f6f8;
      --text:#d8dfe7; --muted:#99a6b5; --line:#2a3541; --accent:#58bca5;
      --accent-soft:#16382f; --positive:#43c590; --negative:#ff6b73;
      --warning:#e4ad58; --risk:#ff747c; --shadow:0 14px 38px rgba(0,0,0,.25);
    """
    if theme == "dark":
        override = f"<style>:root,body,.stApp{{{dark_tokens}}}</style>"
    elif theme == "system":
        override = f"<style>@media(prefers-color-scheme:dark){{:root,body,.stApp{{{dark_tokens}}}}}</style>"
    else:
        override = ""
    if override:
        st.markdown(override, unsafe_allow_html=True)


def render_market_scene() -> str:
    random.seed(21)
    candles = []
    for index in range(28):
        height = random.randint(14, 54)
        bottom = random.randint(18, 65)
        color = "var(--positive)" if random.random() > .45 else "var(--negative)"
        candles.append(
            f'<i class="candle" style="--left:{index * 3.65}%;--bottom:{bottom}%;--h:{height}px;--color:{color};--dur:{2.8 + index % 5 * .35}s;--delay:-{index * .17}s"></i>'
        )
    return '<div class="fs-kline" aria-hidden="true"><div class="fs-kline-grid"></div>' + "".join(candles) + "</div>"
