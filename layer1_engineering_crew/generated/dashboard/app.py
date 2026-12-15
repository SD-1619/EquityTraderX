"""EquityTraderX Dashboard - Streamlit multi-page app (dark theme)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st

st.set_page_config(
    page_title="EquityTraderX",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Dark theme via custom CSS
st.markdown("""
<style>
    .stApp { background-color: #0e1117; color: #fafafa; }
    .metric-card { background: #1c1f26; border-radius: 8px; padding: 16px; margin: 4px; }
    .status-running  { color: #00c853; font-weight: bold; }
    .status-stopped  { color: #ff5252; font-weight: bold; }
    .status-paused   { color: #ffd600; font-weight: bold; }
    .rec-buy  { color: #00c853; font-weight: bold; }
    .rec-sell { color: #ff5252; font-weight: bold; }
    .rec-hold { color: #ffd600; font-weight: bold; }
    div[data-testid="metric-container"] { background: #1c1f26; border-radius: 8px; padding: 10px; }
</style>
""", unsafe_allow_html=True)

from dashboard.state import render_demo_banner
render_demo_banner()

# ── Sidebar navigation ──────────────────────────────────────────────────────
st.sidebar.title("EquityTraderX 📈")
st.sidebar.markdown("---")

try:
    from dashboard.state import get_system_stats
    stats = get_system_stats()
    st.sidebar.metric("Total Cycles", stats.get('total_cycles', 0))
    st.sidebar.metric("DB Size (MB)", f"{stats.get('db_size_mb', 0):.2f}")
    last = stats.get('last_cycle', '')
    st.sidebar.caption(f"Last cycle: {last[:19] if last else 'None'}")
except Exception:
    st.sidebar.caption("System stats unavailable")

st.sidebar.markdown("---")
st.sidebar.markdown("**Navigation**")
st.sidebar.markdown("Use the pages in the sidebar to navigate:")
st.sidebar.markdown("- 🔴 Live Trading")
st.sidebar.markdown("- 🤖 Agent Activity")
st.sidebar.markdown("- 📋 Reasoning Log")
st.sidebar.markdown("- 📊 A/B/C Comparison")
st.sidebar.markdown("- ⚙️ Settings")

# ── Home page ────────────────────────────────────────────────────────────────
st.title("EquityTraderX - Agentic Trading System")
st.markdown("Multi-config paper trading experiment with LangGraph + LLM analyst pipeline.")

col1, col2, col3 = st.columns(3)

configs = ['A', 'B', 'C']
try:
    from dashboard.state import read_simulation_status
    for i, cfg in enumerate(configs):
        status_data = read_simulation_status(cfg)
        status = status_data.get('status', 'stopped')
        css_cls = f"status-{status}"
        with [col1, col2, col3][i]:
            st.markdown(f"#### Config {cfg}")
            st.markdown(f"Status: <span class='{css_cls}'>{status.upper()}</span>",
                        unsafe_allow_html=True)
            last = status_data.get('last_cycle', '')
            st.caption(f"Last: {last[:40] if last else 'No cycles yet'}")
except Exception as e:
    st.warning(f"Could not read simulation status: {e}")

st.markdown("---")
st.markdown("""
### Architecture
- **11-node LangGraph pipeline**: Ticker → Research → 3 Analysts (parallel) → Coordinator → Risk → Execution → Reflection → Log
- **3 A/B/C configs**: Claude Sonnet / xAI Grok / Mixed
- **Hybrid agents**: Python rules + LLM explanation (Risk Manager, Technical Analyst)
- **Persistence**: SQLite with 10 tables per cycle
""")
