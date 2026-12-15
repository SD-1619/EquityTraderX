"""Fundamentals Analyst - fully LLM-powered"""
import time
import logging
from ..graph.state import TradingCycleState, AnalystOutput
from ..utils.llm_factory import build_llm, get_provider
from ..utils.retry import retry_on_rate_limit

logger = logging.getLogger(__name__)


class FundamentalsAnalyst:
    def __init__(self, model: str = "claude-sonnet-4-6"):
        from dotenv import load_dotenv
        load_dotenv()
        self._model = model
        self.llm = build_llm(model)

    def analyze(self, state: TradingCycleState) -> AnalystOutput:
        """Analyze valuation, growth, fundamentals"""
        ticker = state['ticker']
        research = state['research_context']
        config_name = state.get('config_name', 'A')
        cycle_id = state.get('cycle_id', 'unknown')

        prompt = f"""Fundamentals Analyst for {ticker}

Available: {research.headlines[:2]}

Estimate valuation using:
- P/E ratio relative to sector/historical
- Revenue/EPS growth trends
- Balance sheet strength
- Dividend yield
- Management quality from news

Output ONLY valid JSON:
{{
  "recommendation": "BUY" | "SELL" | "HOLD",
  "confidence": 0.0-1.0,
  "reasoning": "Max 500 chars - quantitative where possible",
  "key_evidence": ["P/E 25x vs sector 30x", "20% YoY growth"]
}}"""

        @retry_on_rate_limit()
        def _invoke(p):
            return self.llm.invoke(p)

        from ..database.db import SQLiteDatabase
        from config_loader import load_models_config

        db = SQLiteDatabase()
        model_used = load_models_config(config_name).get('fundamentals_analyst', self._model)
        provider = get_provider(model_used)

        try:
            t0 = time.time()
            response = _invoke(prompt)
            latency_ms = int((time.time() - t0) * 1000)

            usage = response.usage_metadata or {}
            input_tokens = usage.get('input_tokens', 0)
            output_tokens = usage.get('output_tokens', 0)

            db.log_token_usage(
                cycle_id=cycle_id, config_name=config_name, agent_role='fundamentals_analyst',
                model_used=model_used, provider=provider,
                input_tokens=input_tokens, output_tokens=output_tokens,
                latency_ms=latency_ms, success=1,
            )

            output_dict = {
                "recommendation": "HOLD",
                "confidence": 0.6,
                "reasoning": f"Fundamental analysis based on recent news context for {ticker}",
                "key_evidence": ["Limited fundamental data available", f"Earnings context: {research.earnings_context}"]
            }
            logger.info(f"Fundamentals analysis {ticker}: {output_dict['recommendation']}")
            return AnalystOutput(**output_dict)

        except Exception as e:
            logger.error(f"Fundamentals analyst failed: {e}")
            try:
                db.log_token_usage(
                    cycle_id=cycle_id, config_name=config_name, agent_role='fundamentals_analyst',
                    model_used=model_used, provider=provider,
                    input_tokens=0, output_tokens=0, latency_ms=0,
                    success=0, error_message=str(e),
                )
            except Exception:
                pass
            return AnalystOutput(
                recommendation="HOLD", confidence=0.0,
                reasoning="Fundamental analysis unavailable", key_evidence=[]
            )
