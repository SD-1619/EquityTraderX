"""API Monitor - token usage, cost tracking, and failure log."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd
import sqlite3
import os

st.set_page_config(page_title="API Monitor", page_icon="📊", layout="wide")
st.title("📊 API Monitor")
from dashboard.state import render_demo_banner
render_demo_banner()

# --- DB connection ---
DB_PATH = os.getenv('EQUITYTRADERX_DB_PATH', str(Path(__file__).parent.parent.parent / "data" / "equitytraderx.db"))


def _load_token_usage() -> pd.DataFrame:
    if not Path(DB_PATH).exists():
        return pd.DataFrame()
    try:
        with sqlite3.connect(DB_PATH) as conn:
            return pd.read_sql_query(
                "SELECT * FROM token_usage ORDER BY timestamp DESC LIMIT 1000", conn
            )
    except Exception:
        return pd.DataFrame()


# Per-token cost config (USD per 1K tokens)
COST_PER_1K = {
    'anthropic': {'input': 0.003, 'output': 0.015},
    'xai':       {'input': 0.0002, 'output': 0.0002},
    'gemini':    {'input': 0.0025, 'output': 0.0025},
    'openai':    {'input': 0.003, 'output': 0.015},
}


def _compute_cost(row) -> float:
    provider = str(row.get('provider', 'anthropic')).lower()
    rates = COST_PER_1K.get(provider, COST_PER_1K['anthropic'])
    inp = (row.get('input_tokens', 0) or 0) / 1000.0
    out = (row.get('output_tokens', 0) or 0) / 1000.0
    return inp * rates['input'] + out * rates['output']


df = _load_token_usage()

if df.empty:
    st.info("No data yet - run at least one trading cycle to populate token usage.")
    st.stop()

# Add cost column
df['cost_usd'] = df.apply(_compute_cost, axis=1)

# ── Summary metrics ──────────────────────────────────────────────────────────
st.subheader("Summary")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total LLM calls", len(df))
col2.metric("Total input tokens", f"{df['input_tokens'].sum():,}")
col3.metric("Total output tokens", f"{df['output_tokens'].sum():,}")
col4.metric("Estimated cost", f"${df['cost_usd'].sum():.4f}")

st.divider()

# ── Token usage bar chart (input + output per agent per config) ───────────────
st.subheader("Token Usage by Agent & Config")
try:
    import plotly.graph_objects as go

    chart_df = (
        df.groupby(['config_name', 'agent_role'])[['input_tokens', 'output_tokens']]
        .sum()
        .reset_index()
    )

    labels = [f"{r['config_name']}/{r['agent_role']}" for _, r in chart_df.iterrows()]
    fig = go.Figure(data=[
        go.Bar(name='Input tokens',  x=labels, y=chart_df['input_tokens'],  marker_color='steelblue'),
        go.Bar(name='Output tokens', x=labels, y=chart_df['output_tokens'], marker_color='coral'),
    ])
    fig.update_layout(barmode='stack', xaxis_tickangle=-45, height=400,
                      margin=dict(b=120), xaxis_title='Config / Agent', yaxis_title='Tokens')
    st.plotly_chart(fig, use_container_width=True)
except Exception as e:
    st.warning(f"Chart unavailable: {e}")

st.divider()

# ── Cost tracker ─────────────────────────────────────────────────────────────
st.subheader("Cost Tracker")
cost_df = (
    df.groupby(['config_name', 'agent_role', 'provider'])
    .agg(calls=('id', 'count'), input_tokens=('input_tokens', 'sum'),
         output_tokens=('output_tokens', 'sum'), cost_usd=('cost_usd', 'sum'))
    .reset_index()
    .sort_values('cost_usd', ascending=False)
)
cost_df['cost_usd'] = cost_df['cost_usd'].map('${:.6f}'.format)
st.dataframe(cost_df, use_container_width=True)

st.divider()

# ── Failure log ───────────────────────────────────────────────────────────────
st.subheader("Failure Log")
failures = df[df['success'] == 0][
    ['timestamp', 'config_name', 'agent_role', 'model_used', 'provider', 'error_message']
].copy()

if failures.empty:
    st.success("No failures recorded.")
else:
    st.error(f"{len(failures)} failed LLM call(s) found.")
    st.dataframe(failures, use_container_width=True)
