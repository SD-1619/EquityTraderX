"""Reasoning Log page - full cycle details with analyst reasoning chains"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import streamlit as st
import json

st.set_page_config(page_title="Reasoning Log | EquityTraderX", layout="wide")
st.title("📋 Reasoning Log")
from dashboard.state import render_demo_banner
render_demo_banner()

config = st.sidebar.selectbox("Config", ["A", "B", "C"], key="rl_config")

try:
    from dashboard.state import get_recent_cycles, get_cycle_details

    cycles = get_recent_cycles(config, limit=30)

    if not cycles:
        st.info("No cycles recorded yet.")
        st.stop()

    # Cycle selector
    cycle_options = {c['cycle_id']: c for c in cycles}
    selected_id = st.selectbox(
        "Select Cycle",
        options=list(cycle_options.keys()),
        format_func=lambda x: f"{x} ({cycle_options[x].get('ticker', '?')} @ {str(cycle_options[x].get('timestamp', ''))[:19]})"
    )

    if not selected_id:
        st.stop()

    details = get_cycle_details(selected_id)
    if not details:
        st.warning(f"No details found for cycle {selected_id}")
        st.stop()

    # ── Cycle header ─────────────────────────────────────────────────────────
    cycle_info = details.get('cycle', {})
    st.markdown(f"### Cycle: `{selected_id}`")
    c1, c2, c3 = st.columns(3)
    c1.metric("Ticker",    cycle_info.get('ticker', 'N/A'))
    c2.metric("Timestamp", str(cycle_info.get('timestamp', 'N/A'))[:19])
    c3.metric("Status",    cycle_info.get('status', 'N/A'))

    st.markdown("---")

    # ── Analyst outputs ───────────────────────────────────────────────────────
    st.subheader("Analyst Outputs")
    analysts = details.get('analysts', [])
    if analysts:
        cols = st.columns(len(analysts))
        for i, analyst in enumerate(analysts):
            with cols[i]:
                atype = analyst.get('analyst_type', 'unknown')
                rec   = analyst.get('recommendation', 'N/A')
                conf  = analyst.get('confidence', 0)
                rec_color = {'BUY': '#00c853', 'SELL': '#ff5252'}.get(rec, '#ffd600')
                st.markdown(f"**{atype.replace('_', ' ').title()}**")
                st.markdown(f"<span style='color:{rec_color};font-size:1.2em;font-weight:bold'>{rec}</span>",
                            unsafe_allow_html=True)
                st.metric("Confidence", f"{float(conf):.0%}")
                reasoning = analyst.get('reasoning', '')
                if reasoning:
                    with st.expander("Reasoning"):
                        st.write(reasoning)
                evidence = analyst.get('key_evidence', '[]')
                if evidence:
                    try:
                        evs = json.loads(evidence) if isinstance(evidence, str) else evidence
                        if evs:
                            st.markdown("**Key Evidence:**")
                            for e in evs:
                                st.markdown(f"- {e}")
                    except Exception:
                        pass
    else:
        st.info("No analyst outputs for this cycle.")

    st.markdown("---")

    # ── Coordinator ───────────────────────────────────────────────────────────
    st.subheader("Coordinator Decision")
    coord = details.get('coordinator')
    if coord:
        rec = coord.get('recommendation', 'N/A')
        rec_color = {'BUY': '#00c853', 'SELL': '#ff5252'}.get(rec, '#ffd600')
        col1, col2 = st.columns(2)
        col1.markdown(f"<span style='color:{rec_color};font-size:1.5em;font-weight:bold'>{rec}</span>",
                      unsafe_allow_html=True)
        col2.metric("Confidence", f"{float(coord.get('confidence', 0)):.0%}")
        weights_raw = coord.get('weights', '{}')
        try:
            weights = json.loads(weights_raw) if isinstance(weights_raw, str) else weights_raw
            st.markdown(f"**Weights:** {weights}")
        except Exception:
            pass
        st.markdown(f"**Consensus:** {coord.get('analyst_consensus', '')}")
        with st.expander("Reasoning"):
            st.write(coord.get('reasoning', ''))
    else:
        st.info("No coordinator output.")

    st.markdown("---")

    # ── Risk Review ───────────────────────────────────────────────────────────
    st.subheader("Risk Review")
    risk = details.get('risk')
    if risk:
        dec = risk.get('decision', 'N/A')
        dec_color = '#00c853' if dec == 'APPROVED' else '#ff5252'
        st.markdown(f"<span style='color:{dec_color};font-size:1.3em;font-weight:bold'>{dec}</span>",
                    unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        c1.metric("Position Check", "✅" if risk.get('position_check') else "❌")
        c2.metric("Sector Check",   "✅" if risk.get('sector_check') else "❌")
        c3.metric("Cash Check",     "✅" if risk.get('cash_check') else "❌")
        with st.expander("Explanation"):
            st.write(risk.get('explanation', ''))
    else:
        st.info("No risk review for this cycle.")

    st.markdown("---")

    # ── Reflection ────────────────────────────────────────────────────────────
    st.subheader("Reflection")
    refl = details.get('reflection')
    if refl:
        c1, c2, c3 = st.columns(3)
        c1.metric("Groundedness", f"{float(refl.get('groundedness_score', 0)):.1f}/10")
        c2.metric("Evidence Coverage", f"{float(refl.get('evidence_coverage', 0)):.1f}/10")
        c3.metric("Quality", refl.get('overall_quality', 'N/A').upper())
        suggestions_raw = refl.get('suggestions', '[]')
        try:
            suggs = json.loads(suggestions_raw) if isinstance(suggestions_raw, str) else suggestions_raw
            if suggs:
                with st.expander("Suggestions"):
                    for s in suggs:
                        st.markdown(f"- {s}")
        except Exception:
            pass
    else:
        st.info("No reflection output for this cycle.")

except Exception as e:
    st.error(f"Error loading reasoning log: {e}")
