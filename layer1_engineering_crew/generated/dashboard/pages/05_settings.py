"""Settings page - view config, model assignments, risk limits"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import yaml

st.set_page_config(page_title="Settings | EquityTraderX", layout="wide")
st.title("⚙️ Settings")
from dashboard.state import render_demo_banner, is_demo_mode
render_demo_banner()

# ── Config files ──────────────────────────────────────────────────────────────
def _load_yaml(path: str) -> dict:
    try:
        p = Path(path)
        if p.exists():
            with open(p) as f:
                return yaml.safe_load(f) or {}
        return {}
    except Exception as e:
        return {'error': str(e)}

BASE = Path(__file__).parent.parent.parent / "config"

tab1, tab2, tab3, tab4 = st.tabs(["Models", "Simulation", "Watchlist", "Environment"])

with tab1:
    st.subheader("Model Assignments (config/models.yaml)")
    models = _load_yaml(BASE / "models.yaml")
    if models:
        for cfg_name, cfg_models in models.items():
            with st.expander(f"Config {cfg_name.upper()}", expanded=True):
                if isinstance(cfg_models, dict):
                    for agent, model in cfg_models.items():
                        st.markdown(f"**{agent}**: `{model}`")
                else:
                    st.markdown(f"All agents: `{cfg_models}`")
    else:
        st.warning("models.yaml not found or empty.")

with tab2:
    st.subheader("Simulation Parameters (config/simulation.yaml)")
    sim = _load_yaml(BASE / "simulation.yaml")
    if sim:
        c1, c2 = st.columns(2)
        c1.metric("Starting Capital",    f"${sim.get('starting_capital', 100000):,.0f}")
        c2.metric("Cycle Interval (min)", sim.get('cycle_interval_minutes', 60))

        risk = sim.get('risk_limits', {})
        if risk:
            st.markdown("**Risk Limits:**")
            rc1, rc2, rc3 = st.columns(3)
            rc1.metric("Max Position %",  f"{risk.get('max_position_pct', 0.15):.0%}")
            rc2.metric("Max Sector %",    f"{risk.get('max_sector_pct', 0.40):.0%}")
            rc3.metric("Min Cash %",      f"{risk.get('min_cash_pct', 0.05):.0%}")

        trade_size = sim.get('trade_size_pct', 0.10)
        st.metric("Trade Size %", f"{trade_size:.0%}")
    else:
        st.warning("simulation.yaml not found or empty.")

with tab3:
    st.subheader("Watchlist (config/watchlist.yaml)")
    watchlist = _load_yaml(BASE / "watchlist.yaml")
    if watchlist:
        tickers = watchlist.get('rotation_order', [])
        sectors = watchlist.get('sectors', {})
        if tickers:
            df_data = [{'Ticker': t, 'Sector': sectors.get(t, 'Unknown')} for t in tickers]
            import pandas as pd
            st.dataframe(pd.DataFrame(df_data), use_container_width=True, hide_index=True)
    else:
        st.warning("watchlist.yaml not found or empty.")

with tab4:
    st.subheader("Environment Variables")
    import os
    if is_demo_mode():
        st.caption("API keys are not needed to view this archived run.")
    else:
        env_vars = [
            ('ANTHROPIC_API_KEY',  'Claude models'),
            ('OPENAI_API_KEY',     'OpenAI models'),
            ('GOOGLE_API_KEY',     'Gemini models'),
            ('BRAVE_SEARCH_API_KEY', 'Web search (optional)'),
            ('FINNHUB_API_KEY',    'Earnings data (optional)'),
        ]
        rows = []
        for var, desc in env_vars:
            val = os.getenv(var, '')
            rows.append({
                'Variable': var,
                'Status':   '✅ Set' if val else '❌ Missing',
                'Purpose':  desc,
            })
        import pandas as pd
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        st.caption("API keys are read from environment variables or .env file.")

# ── Database info ──────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("Database")
db_path = Path("data/equitytraderx.db")
if db_path.exists():
    size_mb = db_path.stat().st_size / (1024 * 1024)
    st.success(f"Database found: `{db_path}` ({size_mb:.2f} MB)")
else:
    st.warning(f"Database not found at `{db_path}`. It will be created on first run.")
