"""Reflection Agent - scores groundedness and evidence coverage of the full cycle"""
import time
import logging
from ..graph.state import TradingCycleState, ReflectionOutput
from ..utils.llm_factory import build_llm, get_provider
from ..utils.retry import retry_on_rate_limit

logger = logging.getLogger(__name__)


class ReflectionAgent:
    def __init__(self, model: str = "claude-sonnet-4-6"):
        from dotenv import load_dotenv
        load_dotenv()
        self._model = model
        self.llm = None
        try:
            self.llm = build_llm(model)
        except Exception:
            pass

    def reflect(self, state: TradingCycleState) -> ReflectionOutput:
        """Score groundedness and evidence coverage of the full analysis cycle."""
        ticker       = state.get('ticker', 'UNKNOWN')
        config_name  = state.get('config_name', 'A')
        cycle_id     = state.get('cycle_id', 'unknown')
        news_out     = state.get('news_analyst_output')
        fund_out     = state.get('fundamentals_analyst_output')
        tech_out     = state.get('technical_analyst_output')
        coord_out    = state.get('coordinator_output')
        risk_out     = state.get('risk_manager_output')
        exec_result  = state.get('execution_result')
        research     = state.get('research_context')

        def _safe_rec(o):
            return getattr(o, 'recommendation', 'N/A') if o else 'N/A'

        def _safe_reasoning(o):
            return getattr(o, 'reasoning', '')[:200] if o else ''

        headlines = []
        if research is not None:
            if hasattr(research, 'headlines'):
                headlines = research.headlines[:5]
            elif isinstance(research, dict):
                headlines = research.get('headlines', [])[:5]

        cycle_summary = f"""CYCLE SUMMARY for {ticker}:
News analyst: {_safe_rec(news_out)} - {_safe_reasoning(news_out)}
Fundamentals: {_safe_rec(fund_out)} - {_safe_reasoning(fund_out)}
Technical:    {_safe_rec(tech_out)} - {_safe_reasoning(tech_out)}
Coordinator:  {_safe_rec(coord_out)} - {_safe_reasoning(coord_out)}
Risk decision: {getattr(risk_out, 'decision', 'N/A') if risk_out else 'N/A'}
Execution:    {getattr(exec_result, 'action', 'N/A') if exec_result else 'N/A'}
Headlines used: {headlines}"""

        prompt = f"""{cycle_summary}

Evaluate this trading cycle:
1. groundedness_score (0-10): How well are decisions backed by evidence?
2. evidence_coverage (0-10): How thoroughly was available evidence used?
3. overall_quality: "high" | "medium" | "low"
4. unsupported_claims: list of claims made without evidence
5. suggestions: list of strengths (prefix "STRENGTH:") and improvements

Output ONLY valid JSON:
{{
  "groundedness_score": 0.0-10.0,
  "evidence_coverage": 0.0-10.0,
  "overall_quality": "high" | "medium" | "low",
  "unsupported_claims": ["claim1"],
  "suggestions": ["STRENGTH: ...", "IMPROVEMENT: ..."]
}}"""

        if self.llm is None:
            return self._heuristic_reflect(state, news_out, fund_out, tech_out, coord_out, risk_out)

        @retry_on_rate_limit()
        def _invoke(p):
            return self.llm.invoke(p)

        from ..database.db import SQLiteDatabase
        from config_loader import load_models_config

        db = SQLiteDatabase()
        model_used = load_models_config(config_name).get('reflection_agent', self._model)
        provider = get_provider(model_used)

        try:
            t0 = time.time()
            response = _invoke(prompt)
            latency_ms = int((time.time() - t0) * 1000)

            usage = response.usage_metadata or {}
            input_tokens = usage.get('input_tokens', 0)
            output_tokens = usage.get('output_tokens', 0)

            db.log_token_usage(
                cycle_id=cycle_id, config_name=config_name, agent_role='reflection_agent',
                model_used=model_used, provider=provider,
                input_tokens=input_tokens, output_tokens=output_tokens,
                latency_ms=latency_ms, success=1,
            )

            import json as _json, re
            m = re.search(r'\{[^{}]*"groundedness_score"[^{}]*\}', response.content, re.DOTALL)
            if m:
                d = _json.loads(m.group())
                quality = str(d.get("overall_quality", "medium")).lower()
                if quality not in ("high", "medium", "low"):
                    quality = "medium"
                out = ReflectionOutput(
                    groundedness_score=float(d.get("groundedness_score", 5.0)),
                    evidence_coverage=float(d.get("evidence_coverage", 5.0)),
                    unsupported_claims=list(d.get("unsupported_claims", [])),
                    suggestions=list(d.get("suggestions", [])),
                    overall_quality=quality,
                )
                logger.info(f"Reflection {ticker}: {quality} ({out.groundedness_score:.1f}/10)")
                return out
            raise ValueError("No JSON found")

        except Exception as e:
            logger.warning(f"Reflection agent LLM failed ({e}), using Python fallback")
            try:
                db.log_token_usage(
                    cycle_id=cycle_id, config_name=config_name, agent_role='reflection_agent',
                    model_used=model_used, provider=provider,
                    input_tokens=0, output_tokens=0, latency_ms=0,
                    success=0, error_message=str(e),
                )
            except Exception:
                pass

        return self._heuristic_reflect(state, news_out, fund_out, tech_out, coord_out, risk_out)

    def _heuristic_reflect(self, state, news_out, fund_out, tech_out, coord_out, risk_out) -> ReflectionOutput:
        """Heuristic fallback when LLM unavailable."""
        analysts_present = sum(x is not None for x in [news_out, fund_out, tech_out])
        has_coord  = coord_out is not None
        has_risk   = risk_out  is not None

        evidence_items = 0
        for o in [news_out, fund_out, tech_out]:
            if o is not None and hasattr(o, 'key_evidence'):
                evidence_items += len(o.key_evidence or [])

        groundedness = min(10.0, 3.0 * analysts_present + (2.0 if has_coord else 0) + (1.0 if has_risk else 0))
        evidence_cov = min(10.0, float(evidence_items) * 1.5)

        if groundedness >= 7:
            quality = "high"
        elif groundedness >= 4:
            quality = "medium"
        else:
            quality = "low"

        unsupported = []
        if analysts_present < 3:
            unsupported.append("Missing analyst inputs reduce decision quality")

        suggestions = [
            f"STRENGTH: {analysts_present}/3 analysts contributed",
            f"STRENGTH: Coordinator present" if has_coord else "IMPROVEMENT: Coordinator output missing",
            f"IMPROVEMENT: Collect more key_evidence items" if evidence_items < 6 else "STRENGTH: Good evidence coverage",
        ]

        return ReflectionOutput(
            groundedness_score=groundedness,
            evidence_coverage=evidence_cov,
            unsupported_claims=unsupported,
            suggestions=suggestions,
            overall_quality=quality,
        )
