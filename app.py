"""ClientBridge weather dashboard.

Run:  uv run streamlit run app.py
      CONFIG_PATH=config.broken.json uv run streamlit run app.py
"""

import html
import json
import os
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv

from forward_deployee.config import ConfigError, load_config
from forward_deployee.dashboard import fetch_rows, format_age, is_stale
from forward_deployee.weather_client import ApiClient, ApiClientError

load_dotenv()
CONFIG_PATH = os.getenv("CONFIG_PATH", "config.json")

st.set_page_config(page_title="ClientBridge dashboard", page_icon="🌤️", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
.stApp { background: var(--bg); }
[data-testid="stHeader"] { background: transparent; }
.block-container, [data-testid="stMainBlockContainer"] { padding-top: 2.5rem; max-width: 1180px; }
html, body, .stApp, .stApp p, .stApp button {
  font-family: "Inter", -apple-system, "Segoe UI", system-ui, sans-serif; color: var(--ink);
}
.cb-eyebrow { font-size: .72rem; letter-spacing: .14em; text-transform: uppercase;
  color: var(--accent); font-weight: 600; margin-bottom: .35rem; }
.cb-title { font-size: 2.1rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.15; margin: 0; }
.cb-sub { color: var(--muted); font-size: .92rem; margin-top: .4rem; }
.cb-live { display: inline-flex; align-items: center; gap: .45rem; font-size: .82rem; color: var(--muted);
  background: var(--surface); border: 1px solid var(--line); border-radius: 999px; padding: .3rem .75rem; }
.cb-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ok);
  box-shadow: 0 0 0 3px var(--dot-ring); }
/* Refresh button: a small patch of sky */
.stButton button {
  background: var(--btn-sky);
  background-size: 160% 160%; background-position: 0% 50%;
  color: #fff; border: 0; border-radius: 999px; padding: .55rem 1.2rem; font-weight: 600;
  box-shadow: var(--btn-shadow), inset 0 1px 0 rgba(255,255,255,.35);
  transition: background-position .5s ease, transform .15s ease, box-shadow .2s ease;
}
/* Icon comes from the theme (sun by day, moon by night), so Auto mode follows the OS too */
.stButton button p::before { content: var(--btn-icon); margin-right: .45rem; }
.stButton button p { color: #fff; font-weight: 600; text-shadow: var(--btn-text-shadow); }
.stButton button:hover {
  background-position: 100% 50%; color: #fff; transform: translateY(-1px);
  box-shadow: var(--btn-shadow-hover), inset 0 1px 0 rgba(255,255,255,.4);
}
.stButton button:active { transform: translateY(0); }
.stButton button:focus:not(:active) { color: #fff; border: 0; }
.cb-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: .75rem; margin: 1.6rem 0 1.2rem; }
.cb-stat { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: .8rem 1rem; }
.cb-stat-n { font-size: 1.5rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.cb-stat-l { font-size: .75rem; color: var(--muted); text-transform: uppercase; letter-spacing: .08em; }
.cb-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 1rem; }
.cb-card { background: var(--surface); border: 1px solid var(--line); border-radius: 16px;
  padding: 1.1rem 1.2rem 1rem; position: relative; overflow: hidden; }
.cb-card::before { content: ""; position: absolute; inset: 0 0 auto 0; height: 4px; background: var(--ok); }
.cb-card.heat::before { background: var(--heat); }
.cb-card.cold::before { background: var(--cold); }
.cb-card.error { border-style: dashed; border-color: var(--err-line); background: var(--err-surface); }
.cb-card.error::before { background: var(--err); }
.cb-top { display: flex; justify-content: space-between; align-items: center; gap: .5rem; }
.cb-label { font-size: .74rem; font-weight: 600; letter-spacing: .1em; text-transform: uppercase; color: var(--muted); }
.cb-pill { font-size: .7rem; font-weight: 600; border-radius: 999px; padding: .18rem .55rem; white-space: nowrap; }
.cb-pill.ok { color: var(--ok); background: var(--ok-bg); }
.cb-pill.heat { color: var(--heat); background: var(--heat-bg); }
.cb-pill.cold { color: var(--cold); background: var(--cold-bg); }
.cb-pill.error { color: var(--err); background: var(--err-bg); }
.cb-place { font-size: .9rem; margin-top: .2rem; color: var(--ink); }
.cb-temp-row { display: flex; align-items: flex-end; justify-content: space-between; margin: .7rem 0 .1rem; }
.cb-temp { font-size: 2.9rem; font-weight: 700; letter-spacing: -.03em; line-height: 1;
  font-variant-numeric: tabular-nums; }
.cb-unit { font-size: 1.1rem; font-weight: 500; color: var(--muted); margin-left: .15rem; }
.cb-icon { font-size: 2rem; line-height: 1; }
.cb-desc { color: var(--muted); font-size: .9rem; }
.cb-meta { display: flex; gap: 1.2rem; border-top: 1px solid var(--line); margin-top: .9rem; padding-top: .7rem;
  font-size: .82rem; color: var(--muted); }
.cb-meta b { color: var(--ink); font-weight: 600; }
.cb-note { margin-top: .6rem; font-size: .8rem; font-weight: 500; }
.cb-card.heat .cb-note { color: var(--heat); }
.cb-card.cold .cb-note { color: var(--cold); }
.cb-err-msg { margin-top: .9rem; font-weight: 600; color: var(--err); font-size: .95rem; }
.cb-hint { margin-top: .5rem; font-size: .82rem; color: var(--muted); }
.cb-hint code { background: var(--err-bg); color: var(--err); padding: .05rem .35rem; border-radius: 4px; }
.cb-config-error { background: var(--surface); border: 1px dashed var(--err-line); border-radius: 16px; padding: 1.4rem; margin-top: 1.5rem; }
[data-testid="stButtonGroup"] button { background: var(--surface); color: var(--muted);
  border: 1px solid var(--line); font-size: .8rem; }
[data-testid="stButtonGroup"] button[aria-checked="true"] {
  background: var(--chip-active) !important; color: var(--ink) !important;
  border-color: var(--line) !important; font-weight: 600; }
[data-testid="stButtonGroup"] button p { color: inherit; }
[data-testid="stSpinner"], [data-testid="stSpinner"] p { color: var(--muted); }
[data-testid="stTooltipContent"], [data-testid="stTooltipContent"] p { background: var(--surface); color: var(--ink); }
@media (max-width: 720px) { .cb-stats { grid-template-columns: repeat(2, 1fr); } }
</style>
"""
LIGHT_VARS = """
  --bg: #F5F3EE; --surface: #FFFFFF; --ink: #1A1A1A; --muted: #6B6760; --line: #E4E0D8;
  --accent: #2F5D50; --chip-active: #ECE8DF;
  --ok: #15803D; --ok-bg: #ECFDF3; --heat: #C2410C; --heat-bg: #FFF1E8;
  --cold: #1D4ED8; --cold-bg: #EAF1FF; --err: #B42318; --err-bg: #FEF3F2;
  --err-line: #F1B5AF; --err-surface: #FFFBFA; --dot-ring: rgba(21,128,61,.15);
  --btn-icon: "🌤️";
  /* daytime sky that warms into sunrise on hover */
  --btn-sky: linear-gradient(135deg, #5B9BD5 0%, #8EC5E8 55%, #FFD58A 100%);
  --btn-shadow: 0 6px 16px -6px rgba(66,133,196,.55);
  --btn-shadow-hover: 0 10px 22px -8px rgba(240,170,70,.6);
  --btn-text-shadow: 0 1px 2px rgba(30,70,110,.35);
"""

DARK_VARS = """
  --bg: #0E1318; --surface: #161D25; --ink: #E9E6E0; --muted: #96A1AC; --line: #26313C;
  --accent: #8CC7B0; --chip-active: #22303C;
  --ok: #4ADE80; --ok-bg: rgba(74,222,128,.12); --heat: #FB923C; --heat-bg: rgba(251,146,60,.14);
  --cold: #7CB4FF; --cold-bg: rgba(124,180,255,.14); --err: #F87171; --err-bg: rgba(248,113,113,.12);
  --err-line: #5C2B2B; --err-surface: #1C1518; --dot-ring: rgba(74,222,128,.18);
  --btn-icon: "🌙";
  /* night sky that glows into moonlight on hover */
  --btn-sky: linear-gradient(135deg, #1B2A4A 0%, #34507E 55%, #8F86D6 100%);
  --btn-shadow: 0 6px 18px -6px rgba(110,120,220,.45);
  --btn-shadow-hover: 0 10px 24px -8px rgba(180,170,255,.55);
  --btn-text-shadow: 0 1px 2px rgba(0,0,0,.45);
"""


def theme_css(mode: str) -> str:
    """Light palette by default; dark when chosen, or when the OS is dark in Auto mode."""
    css = f":root {{{LIGHT_VARS}}}"
    if mode == "Night":
        css += f":root {{{DARK_VARS}}}"
    elif mode == "Auto":
        css += f"@media (prefers-color-scheme: dark) {{ :root {{{DARK_VARS}}} }}"
    return f"<style>{css}</style>"


st.markdown(CSS, unsafe_allow_html=True)
# Theme is applied first so even the config-error page gets the right colors.
# The switch below (key="theme") stores the choice in session_state.
st.markdown(theme_css(st.session_state.get("theme") or "Auto"), unsafe_allow_html=True)

e = html.escape  # config values are user-edited text: always escape before putting them in HTML

ICONS = [("thunder", "⛈️"), ("drizzle", "🌦️"), ("rain", "🌧️"), ("snow", "❄️"),
         ("mist", "🌫️"), ("fog", "🌫️"), ("haze", "🌫️"), ("few clouds", "🌤️"),
         ("scattered", "⛅"), ("cloud", "☁️"), ("clear", "☀️")]


def icon_for(description: str) -> str:
    d = description.lower()
    return next((icon for word, icon in ICONS if word in d), "🌡️")


# ---------- config ----------
try:
    config = load_config(CONFIG_PATH)
except ConfigError as err:
    st.markdown(
        f'<div class="cb-eyebrow">ClientBridge · Operations</div>'
        f'<div class="cb-title">Dashboard unavailable</div>'
        f'<div class="cb-config-error"><div class="cb-err-msg">Config error</div>'
        f'<div class="cb-hint">{e(str(err))}</div>'
        f'<div class="cb-hint">Fix the config file, then reload this page.</div></div>',
        unsafe_allow_html=True,
    )
    st.stop()


@st.cache_resource
def get_client(api_key: str | None, units: str) -> ApiClient:
    return ApiClient(api_key, units=units)


try:
    client = get_client(os.getenv("OPENWEATHER_API_KEY"), config["units"])
except ApiClientError as err:
    st.error(str(err))
    st.stop()

# ---------- header ----------
left, right = st.columns([5, 1.4], vertical_alignment="bottom")
with right:
    theme = st.segmented_control(
        "Theme", ["Auto", "Day", "Night"], default="Auto",
        key="theme", label_visibility="collapsed",
    ) or "Auto"  # clicking the active option deselects it; fall back to Auto
    refresh_clicked = st.button(
        "Refresh data", help="Fetch the latest weather from the live API"
    )

state = st.session_state
config_key = json.dumps({"units": config["units"], "items": config["items"]}, sort_keys=True)
now = datetime.now().astimezone()
if (
    refresh_clicked
    or state.get("config_key") != config_key
    or is_stale(state.get("fetched_at"), now, config["refresh_interval_minutes"])
):
    client.clear_cache()
    with st.spinner("Fetching live weather data..."):
        state.rows = fetch_rows(client, config["items"])
    state.fetched_at = datetime.now().astimezone()
    state.config_key = config_key
rows, fetched_at = state.rows, state.fetched_at

with left:
    st.markdown(
        f'<div class="cb-eyebrow">ClientBridge · Operations</div>'
        f'<div class="cb-title">{e(config["client_name"])} weather board</div>'
        f'<div class="cb-sub"><span class="cb-live"><span class="cb-dot"></span>'
        f'Updated {fetched_at:%H:%M:%S %Z} · {format_age(fetched_at, now)}</span>'
        f'&nbsp;&nbsp;Auto-refresh every {config["refresh_interval_minutes"]} min</div>',
        unsafe_allow_html=True,
    )

# ---------- status per card (alerts are computed in fetch_rows) ----------
unit = client.unit_symbol


def status_for(row: dict) -> tuple[str, str]:
    """Card status and the note shown under it."""
    if not row["ok"]:
        return "error", ""
    alert = row.get("alert")
    if alert is None:
        return "ok", ""
    direction = "Above" if alert["kind"] == "heat" else "Below"
    return alert["kind"], f"{direction} {alert['threshold']:g}{unit} threshold"


statuses = [status_for(r) for r in rows]
n_err = sum(s == "error" for s, _ in statuses)
n_alert = sum(s in ("heat", "cold") for s, _ in statuses)

st.markdown(
    '<div class="cb-stats">'
    f'<div class="cb-stat"><div class="cb-stat-n">{len(rows)}</div><div class="cb-stat-l">Tracked</div></div>'
    f'<div class="cb-stat"><div class="cb-stat-n">{len(rows) - n_err}</div><div class="cb-stat-l">Live</div></div>'
    f'<div class="cb-stat"><div class="cb-stat-n">{n_alert}</div><div class="cb-stat-l">Alerts</div></div>'
    f'<div class="cb-stat"><div class="cb-stat-n">{n_err}</div><div class="cb-stat-l">Errors</div></div>'
    '</div>',
    unsafe_allow_html=True,
)

# ---------- cards ----------
PILL = {"ok": "Normal", "heat": "Heat alert", "cold": "Cold alert", "error": "Error"}
cards = []
for row, (status, note) in zip(rows, statuses):
    top = (f'<div class="cb-top"><span class="cb-label">{e(row["label"])}</span>'
           f'<span class="cb-pill {status}">{PILL[status]}</span></div>')
    if status == "error":
        cards.append(
            f'<div class="cb-card error">{top}'
            f'<div class="cb-err-msg">{e(row["error"])}</div>'
            f'<div class="cb-hint">Check <code>{e(row["city"])}</code> in {e(CONFIG_PATH)}</div></div>'
        )
        continue
    d = row["data"]
    cards.append(
        f'<div class="cb-card {status}">{top}'
        f'<div class="cb-place">{e(d["city"])}, {e(d["country"])}</div>'
        f'<div class="cb-temp-row"><span class="cb-temp">{d["temp"]:.1f}<span class="cb-unit">{unit}</span></span>'
        f'<span class="cb-icon">{icon_for(d["description"])}</span></div>'
        f'<div class="cb-desc">{e(d["description"].capitalize())}</div>'
        f'<div class="cb-meta"><span>Feels like <b>{d["feels_like"]:.1f}°</b></span>'
        f'<span>Humidity <b>{d["humidity"]}%</b></span></div>'
        + (f'<div class="cb-note">⚠ {note}</div>' if note else "")
        + '</div>'
    )
st.markdown(f'<div class="cb-grid">{"".join(cards)}</div>', unsafe_allow_html=True)
