"""Coordinator - pure Python dynamic weighting + three-way conflict HOLD rule"""
import logging
from collections import Counter
from typing import Dict, Any, Optional
from ..graph.state import TradingCycleState, CoordinatorOutput, AnalystOutput

logger = logging.getLogger(__name__)

# Dynamic weight regimes
WEIGHTS_EARNINGS   = {'news': 0.50, 'fundamentals': 0.30, 'technical': 0.20}
WEIGHTS_VOLATILITY = {'technical': 0.50, 'news': 0.30, 'fundamentals': 0.20}
WEIGHTS_NORMAL     = {'news': 0.33, 'fundamentals': 0.33, 'technical': 0.34}

HIGH_VOLATILITY_THRESHOLD = 3.0  # abs price_change_pct %


def _get_analyst_output(state: Dict[str, Any], key: str) -> Optional[AnalystOutput]:
    val = state.get(key)
    if isinstance(val, AnalystOutput):
        return val
    return None


class Coordinator:
    def synthesize(self, state: Dict[str, Any]) -> CoordinatorOutput:
        """Dynamic weighting with earnings/volatility priority.
        Three-way conflict (BUY vs SELL vs HOLD) always returns HOLD.
        Any missing analyst → conservative HOLD.
        """
        news_out = _get_analyst_output(state, 'news_analyst_output')
        fund_out = _get_analyst_output(state, 'fundamentals_analyst_output')
        tech_out = _get_analyst_output(state, 'technical_analyst_output')

        # Missing analyst → conservative HOLD
        if news_out is None or fund_out is None or tech_out is None:
            missing = [k for k, v in [
                ('news', news_out), ('fundamentals', fund_out), ('technical', tech_out)
            ] if v is None]
            logger.warning(f"Missing analysts: {missing} - defaulting to HOLD")
            return CoordinatorOutput(
                recommendation="HOLD",
                confidence=0.5,
                reasoning=f"Conservative HOLD: missing analyst inputs ({', '.join(missing)})",
                weights=WEIGHTS_NORMAL.copy(),
                analyst_consensus="INCOMPLETE"
            )

        # Confidence=0.0 abstain filter
        analyst_map_full = {
            'news': news_out,
            'fundamentals': fund_out,
            'technical': tech_out,
        }
        active_analysts = {}
        for name, output in analyst_map_full.items():
            if output.confidence == 0.0:
                logger.warning(f"Analyst {name} excluded from vote (confidence=0.0, likely failed)")
            else:
                active_analysts[name] = output

        if not active_analysts:
            logger.warning("All analysts have confidence=0.0 - outputting HOLD immediately")
            return CoordinatorOutput(
                recommendation="HOLD",
                confidence=0.0,
                reasoning="All analysts abstained (confidence=0.0); defaulting to HOLD.",
                weights=WEIGHTS_NORMAL.copy(),
                analyst_consensus="ALL_ABSTAINED"
            )

        recs = [o.recommendation for o in active_analysts.values()]
        unique_recs = set(recs)

        # Three-way conflict rule: all three differ → HOLD
        if len(unique_recs) == 3:
            counts = Counter(recs)
            consensus_str = ' '.join(f"{v} {k}" for k, v in counts.items())
            weights = _determine_weights(state)
            return CoordinatorOutput(
                recommendation="HOLD",
                confidence=0.5,
                reasoning="Three-way conflict rule: analysts disagree across all directions "
                          f"({recs[0]} / {recs[1]} / {recs[2]}), defaulting to HOLD.",
                weights=weights,
                analyst_consensus=consensus_str
            )

        # Determine dynamic weights and renormalize to active analysts only
        weights = _determine_weights(state)
        active_weight_sum = sum(weights[name] for name in active_analysts)
        if active_weight_sum > 0:
            norm_weights = {name: weights[name] / active_weight_sum for name in active_analysts}
        else:
            equal = 1.0 / len(active_analysts)
            norm_weights = {name: equal for name in active_analysts}

        # Weighted vote across active recommendations
        scores: Dict[str, float] = {'BUY': 0.0, 'SELL': 0.0, 'HOLD': 0.0}
        for name, output in active_analysts.items():
            rec = output.recommendation
            if rec in scores:
                scores[rec] += norm_weights[name] * output.confidence

        recommendation = max(scores, key=scores.get)
        confidence = min(1.0, scores[recommendation])

        counts = Counter(recs)
        consensus_str = ' '.join(f"{v} {k}" for k, v in counts.items())

        weight_parts = ', '.join(
            f"{name}({norm_weights[name]:.0%})×{output.confidence:.2f}"
            for name, output in active_analysts.items()
        )
        reasoning = (
            f"Weighted synthesis [{', '.join(recs)}]: {weight_parts}. "
            f"Winner: {recommendation} (score={confidence:.3f})"
        )

        logger.info(f"Coordinator: {recommendation} ({consensus_str})")
        return CoordinatorOutput(
            recommendation=recommendation,
            confidence=confidence,
            reasoning=reasoning[:2000],
            weights=weights,
            analyst_consensus=consensus_str
        )


def _determine_weights(state: Dict[str, Any]) -> Dict[str, float]:
    """Earnings day → news-heavy; high volatility → technical-heavy; else equal."""
    # Check earnings day
    research = state.get('research_context')
    earnings_ctx = getattr(research, 'earnings_context', None) if research is not None else None
    if earnings_ctx is None and isinstance(research, dict):
        earnings_ctx = research.get('earnings_context', 'none')
    earnings_day = str(earnings_ctx).lower() in ('calendar', 'both')

    if earnings_day:
        return WEIGHTS_EARNINGS.copy()

    # Check high volatility
    market_data = state.get('market_data')
    price_change = 0.0
    if market_data is not None:
        tech_ind = getattr(market_data, 'technical_indicators', None)
        if tech_ind is not None:
            price_change = abs(getattr(tech_ind, 'price_change_pct', 0.0))

    if price_change >= HIGH_VOLATILITY_THRESHOLD:
        return WEIGHTS_VOLATILITY.copy()

    return WEIGHTS_NORMAL.copy()
