"""A/B/C Config Comparison page - portfolio performance across configs"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="A/B/C Comparison | EquityTraderX", layout="wide")
st.title("📊 A/B/C Config Comparison")
from dashboard.state import render_demo_banner
render_demo_banner()

try:
    from dashboard.state import (
        get_recent_cycles, get_system_stats, get_market_value_series, load_evaluation_report,
    )

    # ── System overview ────────────────────────────────────────────────────────
    stats = get_system_stats()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Cycles (all configs)", stats.get('total_cycles', 0))
    c2.metric("DB Size (MB)", f"{stats.get('db_size_mb', 0):.2f}")
    c3.metric("Last Cycle", str(stats.get('last_cycle', 'N/A'))[:19])
    st.markdown("---")

    configs = ['A', 'B', 'C']

    # Read short names from models.yaml so labels stay in sync with config changes
    def _load_config_labels() -> dict:
        try:
            import yaml
            from pathlib import Path
            cfg_file = Path(__file__).parent.parent.parent / "config" / "models.yaml"
            data = yaml.safe_load(cfg_file.read_text())
            return {
                c: f"Config {c} ({data.get(f'config_{c.lower()}', {}).get('name', c)})"
                for c in configs
            }
        except Exception:
            return {'A': 'Config A (All Claude Sonnet)',
                    'B': 'Config B (All xAI Grok)',
                    'C': 'Config C (Mixed Providers)'}

    CONFIG_LABELS = _load_config_labels()

    # ── Portfolio value comparison chart ───────────────────────────────────────
    st.subheader("Portfolio Value by Config (market value)")
    fig = go.Figure()

    colors = {'A': '#00c853', 'B': '#64b5f6', 'C': '#ffb74d'}
    mv = get_market_value_series()
    SHORT_LABELS = {'A': 'A: All Claude', 'B': 'B: All Grok', 'C': 'C: Mixed'}

    if mv:
        for cfg in configs:
            fig.add_trace(go.Scatter(
                x=mv['labels'], y=mv['series'][cfg], mode='lines+markers',
                name=SHORT_LABELS[cfg], line=dict(color=colors[cfg], width=2),
            ))
        fig.add_trace(go.Scatter(
            x=mv['labels'], y=mv['series']['SPY'], mode='lines', name='SPY',
            line=dict(color='#bdbdbd', width=2, dash='dash'), connectgaps=False,
        ))
        fig.add_trace(go.Scatter(
            x=mv['labels'], y=mv['series']['equal_weight'], mode='lines',
            name='Equal-weight 8', line=dict(color='#9e9e9e', width=2, dash='dot'),
        ))
        fig.update_layout(
            paper_bgcolor='#0e1117',
            plot_bgcolor='#1c1f26',
            font=dict(color='#fafafa'),
            xaxis=dict(gridcolor='#2d2d2d', title='Trading day (close)', type='category'),
            yaxis=dict(gridcolor='#2d2d2d', tickprefix='$', title='Value (scaled to $100k start)'),
            legend=dict(bgcolor='#1c1f26', font=dict(color='#fafafa')),
            height=380,
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Cash after the trades so far plus holdings at each day's closing price. "
            "Baselines start at the March 24 close."
        )
    else:
        st.info("No market-value results found. Run scripts/build_results.py to generate them.")

    st.markdown("---")

    # ── Cycle counts per config ────────────────────────────────────────────────
    st.subheader("Cycles Per Config")
    cycle_data = []
    for cfg in configs:
        cycles = get_recent_cycles(cfg, limit=100)
        cycle_data.append({'Config': CONFIG_LABELS[cfg], 'Cycles': len(cycles)})

    df_cycles = pd.DataFrame(cycle_data)
    st.dataframe(df_cycles, use_container_width=True, hide_index=True)

    # ── Evaluation metrics ─────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("Evaluation Metrics")

    _report_data = load_evaluation_report()
    _configs_data = _report_data.get('comparison', {}).get('configs', {})
    _extras = _report_data.get('extras', {})

    if _configs_data:
        _per_cfg = _extras.get('per_config', {})
        _baselines = _extras.get('baselines', {})
        metrics_rows = []
        for cfg_name, metrics in _configs_data.items():
            metrics_rows.append({
                'Config':           f"Config {cfg_name}",
                'Return (market)':  f"{metrics.get('market_value_return', 0):.2%}",
                'Trades':           str(_per_cfg.get(cfg_name, {}).get('n_trades', '')),
                'Cash at end':      f"{metrics.get('ending_cash_pct', 0):.1%}",
                'Avg Grounded':     f"{metrics.get('avg_groundedness', 0):.2f}",
                'Veto Rate':        f"{metrics.get('veto_rate', 0):.1%}",
            })
        for label, key in (('SPY buy and hold', 'spy_buy_hold_return'),
                           ('Equal-weight 8 tickers', 'equal_weight_buy_hold_return')):
            metrics_rows.append({
                'Config': label, 'Return (market)': f"{_baselines.get(key, 0):.2%}",
                'Trades': 'n/a', 'Cash at end': 'n/a', 'Avg Grounded': 'n/a', 'Veto Rate': 'n/a',
            })
        st.dataframe(pd.DataFrame(metrics_rows), use_container_width=True, hide_index=True)
        st.caption(
            "Returns value each config's holdings at the March 30 closing price. "
            "It was a down week for the market. Five trading days is too short to say "
            "any config is a better trader. "
            f"Results come from the code tagged `{_extras.get('generated_from_tag', 'unknown')}`."
        )
    else:
        st.info("No evaluation report found. Run scripts/build_results.py to generate it.")

    with st.expander("Known issues in the experiment version"):
        st.markdown(
            "1. The paper trader's accounting was wrong. Adding to a position inflated its "
            "average price, and positions were valued at that cost, not at market price. "
            "The recorded returns were artifacts. The returns on this page are recomputed "
            "at real closing prices.\n"
            "2. The risk check ignored existing holdings when evaluating a new trade, "
            "so some positions went above the 15% single-position limit.\n"
            "3. The risk and sector checks used hardcoded placeholder prices instead of "
            "real market prices.\n"
            "4. The fundamentals analyst ignored its LLM response and always returned "
            "HOLD with confidence 0.60. Decisions effectively came from 2 analysts.\n\n"
            "All 4 are fixed in later commits."
        )

except Exception as e:
    st.error(f"Error loading comparison data: {e}")
