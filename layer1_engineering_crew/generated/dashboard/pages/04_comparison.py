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
    from dashboard.state import get_recent_portfolio_snapshots, get_recent_cycles, get_system_stats
    from equity_trader.evaluation.comparator import ConfigComparator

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
    st.subheader("Portfolio Value by Config")
    fig = go.Figure()

    colors = {'A': '#00c853', 'B': '#64b5f6', 'C': '#ffb74d'}
    has_data = False

    for cfg in configs:
        snapshots = get_recent_portfolio_snapshots(cfg, limit=50)
        if snapshots:
            df = pd.DataFrame(snapshots)
            fig.add_trace(go.Scatter(
                x=list(range(len(df))),
                y=df['value'].tolist(),
                mode='lines+markers',
                name=CONFIG_LABELS[cfg],
                line=dict(color=colors[cfg], width=2),
                marker=dict(size=4),
            ))
            has_data = True

    if has_data:
        fig.update_layout(
            paper_bgcolor='#0e1117',
            plot_bgcolor='#1c1f26',
            font=dict(color='#fafafa'),
            xaxis=dict(gridcolor='#2d2d2d', title='Cycle'),
            yaxis=dict(gridcolor='#2d2d2d', tickprefix='$', title='Portfolio Value'),
            legend=dict(bgcolor='#1c1f26'),
            height=350,
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No portfolio data yet. Run trading cycles to see comparison.")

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

    import json
    from pathlib import Path

    _outputs_dir = Path(__file__).parent.parent.parent / "outputs"
    _json_report = _outputs_dir / "evaluation_report.json"
    _md_report   = _outputs_dir / "comparison_report.md"

    if _json_report.exists():
        try:
            _report_data = json.loads(_json_report.read_text(encoding='utf-8'))
            _configs_data = _report_data.get('comparison', {}).get('configs', {})
            _winner = _report_data.get('comparison', {}).get('winner', '')
            if _configs_data:
                metrics_rows = []
                for cfg_name, metrics in _configs_data.items():
                    winner_marker = " [WINNER]" if cfg_name == _winner else ""
                    metrics_rows.append({
                        'Config':        f"Config {cfg_name}{winner_marker}",
                        'Total Return':  f"{metrics.get('total_return', 0):.2%}",
                        'Sharpe Ratio':  f"{metrics.get('sharpe_ratio', 0):.3f}",
                        'Alpha':         f"{metrics.get('alpha', 0):.4f}",
                        'Avg Grounded':  f"{metrics.get('avg_groundedness', 0):.2f}",
                        'Veto Rate':     f"{metrics.get('veto_rate', 0):.1%}",
                    })
                df_metrics = pd.DataFrame(metrics_rows)
                st.dataframe(df_metrics, use_container_width=True, hide_index=True)
                if _winner:
                    st.success(f"Winner: Config {_winner} - {_report_data.get('comparison', {}).get('winner_reasoning', '')}")
            else:
                st.info("Evaluation report found but contains no config metrics.")
        except Exception as _e:
            st.warning(f"Could not parse evaluation_report.json: {_e}")
    elif _md_report.exists():
        try:
            st.markdown(_md_report.read_text(encoding='utf-8'))
        except Exception as _e:
            st.warning(f"Could not read comparison_report.md: {_e}")
    else:
        st.info(
            "No evaluation report found. Run: `python run_evaluation.py --configs A,B,C` "
            "from the `generated/` directory to generate metrics."
        )

    # ── Sample-size caption and baselines from extras ─────────────────────
    _extras = _report_data.get('extras', {}) if '_report_data' in dir() else {}
    if _extras:
        _per_cfg = _extras.get('per_config', {})
        _baselines = _extras.get('baselines', {})
        # Pick representative sample sizes (they are the same across configs)
        _first_cfg = next(iter(_per_cfg.values()), {})
        _n_sharpe = _first_cfg.get('n_cycle_returns', '?')
        _n_alpha = _first_cfg.get('n_alpha_days', '?')
        st.caption(
            f"Sharpe is annualized from {_n_sharpe} twenty-minute cycle returns, "
            f"and alpha uses {_n_alpha} daily SPY returns. "
            "With a 5-day window, these numbers are not statistically meaningful. "
            f"Results come from the code tagged `{_extras.get('generated_from_tag', 'unknown')}`."
        )
        if _baselines:
            _spy_ret = _baselines.get('spy_buy_hold_return', 0)
            _ew_ret = _baselines.get('equal_weight_buy_hold_return', 0)
            st.caption(
                f"Baselines over the same window: SPY buy-and-hold {_spy_ret:.2%}, "
                f"equal-weight 8-ticker buy-and-hold {_ew_ret:.2%}."
            )

    with st.expander("Known issues in the experiment version"):
        st.markdown(
            "1. The fundamentals analyst ignored its LLM response and always returned "
            "HOLD with confidence 0.60. Decisions effectively came from 2 analysts.\n"
            "2. The risk check ignored existing holdings when evaluating a new trade, "
            "so some positions went above the 15% single-position limit.\n\n"
            "Both are fixed in later commits."
        )

except Exception as e:
    st.error(f"Error loading comparison data: {e}")
