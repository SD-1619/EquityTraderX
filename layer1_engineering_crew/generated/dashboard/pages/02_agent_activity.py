"""Agent Activity page - real-time feed of agent actions"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd

st.set_page_config(page_title="Agent Activity | EquityTraderX", layout="wide")
st.title("🤖 Agent Activity")
from dashboard.state import render_demo_banner
render_demo_banner()

config = st.sidebar.selectbox("Config", ["All", "A", "B", "C"], key="aa_config")
limit  = st.sidebar.slider("Max entries", 20, 200, 100, step=20, key="aa_limit")

if st.sidebar.button("🔄 Refresh"):
    st.rerun()

try:
    from dashboard.state import get_recent_activity

    cfg_filter = None if config == "All" else config
    activities = get_recent_activity(cfg_filter, limit=limit)

    if activities:
        df = pd.DataFrame(activities)

        # Agent colour mapping
        AGENT_COLORS = {
            'ticker_selector':   '#64b5f6',
            'data_gatherer':     '#81c784',
            'news_analyst':      '#ffb74d',
            'fundamentals_analyst': '#ce93d8',
            'technical_analyst': '#4dd0e1',
            'analyst_merge':     '#a5d6a7',
            'coordinator':       '#fff176',
            'risk_manager':      '#ef9a9a',
            'execution':         '#80cbc4',
            'reflection':        '#b39ddb',
            'cycle_logger':      '#90a4ae',
        }

        # Summary stats
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Events", len(df))
        if 'agent' in df.columns:
            col2.metric("Unique Agents", df['agent'].nunique())
        latest_time = df['time'].iloc[0] if 'time' in df.columns and len(df) > 0 else 'N/A'
        col3.metric("Latest Event", str(latest_time)[:19] if latest_time else 'N/A')

        st.markdown("---")
        st.subheader("Activity Feed")
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No agent activity recorded yet.")

except Exception as e:
    st.error(f"Error loading agent activity: {e}")
