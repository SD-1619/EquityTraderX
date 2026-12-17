"""Live Trading page - portfolio value, recent trades, simulation status"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="Live Trading | EquityTraderX", layout="wide")
st.title("🔴 Live Trading")
from dashboard.state import render_demo_banner
render_demo_banner()

# Config selector
config = st.sidebar.selectbox("Config", ["A", "B", "C"], key="lt_config")

try:
    from dashboard.state import (
        read_simulation_status,
        get_recent_portfolio_snapshots,
        get_recent_trades,
        is_demo_mode,
        get_market_value_series,
        BUG_CAPTION,
    )

    # ── Simulation status ───────────────────────────────────────────────────
    status_data = read_simulation_status(config)
    status = status_data.get('status', 'stopped')
    if is_demo_mode():
        icon = '⚪'
        status_label = 'ARCHIVED'
    else:
        status_colors = {'running': '🟢', 'paused': '🟡', 'stopped': '🔴'}
        icon = status_colors.get(status, '⚪')
        status_label = status.upper()

    col1, col2, col3 = st.columns(3)
    col1.metric("Status", f"{icon} {status_label}")
    col2.metric("Config", config)
    last_cycle = status_data.get('last_cycle', 'None')
    col3.metric("Last Cycle", last_cycle[:30] if last_cycle else 'None')

    st.markdown("---")

    # ── Portfolio value chart ───────────────────────────────────────────────
    st.subheader("Portfolio Value Over Time")
    snapshots = get_recent_portfolio_snapshots(config, limit=50)
    mv = get_market_value_series() if is_demo_mode() else {}

    if mv:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=mv['labels'], y=mv['series'][config], mode='lines+markers',
            name='Market value', line=dict(color='#00c853', width=2),
        ))
        fig.add_trace(go.Scatter(
            x=mv['labels'], y=mv['recorded'][config], mode='lines',
            name='Recorded (cost basis, wrong)', line=dict(color='#ff5252', width=1, dash='dash'),
        ))
        fig.update_layout(
            paper_bgcolor='#0e1117',
            plot_bgcolor='#1c1f26',
            font=dict(color='#fafafa'),
            xaxis=dict(gridcolor='#2d2d2d', title='Trading day (close)', type='category'),
            yaxis=dict(gridcolor='#2d2d2d', tickprefix='$'),
            legend=dict(bgcolor='#1c1f26', font=dict(color='#fafafa')),
            height=300,
            margin=dict(l=0, r=0, t=20, b=0),
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(BUG_CAPTION)
    elif snapshots:
        df = pd.DataFrame(snapshots).iloc[::-1].reset_index(drop=True)
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=list(range(len(df))),
            y=df['value'].tolist(),
            mode='lines+markers',
            name='Portfolio Value',
            line=dict(color='#00c853', width=2),
            fill='tozeroy',
            fillcolor='rgba(0,200,83,0.1)',
        ))
        fig.add_trace(go.Scatter(
            x=list(range(len(df))),
            y=df['cash'].tolist(),
            mode='lines',
            name='Cash',
            line=dict(color='#64b5f6', width=1, dash='dash'),
        ))
        fig.update_layout(
            paper_bgcolor='#0e1117',
            plot_bgcolor='#1c1f26',
            font=dict(color='#fafafa'),
            xaxis=dict(gridcolor='#2d2d2d'),
            yaxis=dict(gridcolor='#2d2d2d', tickprefix='$'),
            legend=dict(bgcolor='#1c1f26', font=dict(color='#fafafa')),
            height=300,
            margin=dict(l=0, r=0, t=20, b=0),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No portfolio snapshots yet. Start a trading cycle to see data.")

    # ── Recent trades ───────────────────────────────────────────────────────
    st.subheader("Recent Trades")
    trades = get_recent_trades(config, limit=20)

    if trades:
        df_trades = pd.DataFrame(trades)
        # Colour-code BUY/SELL/HOLD
        def colour_action(val):
            if val == 'BUY':
                return 'color: #00c853'
            elif val == 'SELL':
                return 'color: #ff5252'
            return 'color: #ffd600'

        styled = df_trades.style.applymap(colour_action, subset=['action'])
        st.dataframe(styled, use_container_width=True, hide_index=True)
    else:
        st.info("No trades recorded yet.")

except Exception as e:
    st.error(f"Error loading trading data: {e}")
    st.info("Make sure the trading system has been started and cycles have run.")
