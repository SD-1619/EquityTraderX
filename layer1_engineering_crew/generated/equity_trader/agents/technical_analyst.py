"""Technical Analyst - HYBRID: Python reads pre-computed indicators, LLM interprets only"""
import time
import logging
from ..graph.state import TradingCycleState, AnalystOutput, TechnicalIndicators
from ..utils.llm_factory import build_llm, get_provider
from ..utils.retry import retry_on_rate_limit

logger = logging.getLogger(__name__)


class TechnicalAnalyst:
    def __init__(self, model: str = "claude-sonnet-4-6"):
        from dotenv import load_dotenv
        load_dotenv()
        self._model = model
        self.llm = None
        try:
            self.llm = build_llm(model)
        except Exception:
            pass

    def analyze(self, state: TradingCycleState) -> AnalystOutput:
        """HYBRID: reads TechnicalIndicators already in state, passes pre-computed numbers to
        LLM for interpretation only. LLM never computes indicators."""
        ticker = state['ticker']
        config_name = state.get('config_name', 'A')
        cycle_id = state.get('cycle_id', 'unknown')

        # --- Python side: extract pre-computed indicators ---
        market_data = state.get('market_data', {})
        if isinstance(market_data, dict):
            indicators = market_data.get('technical_indicators')
        else:
            indicators = getattr(market_data, 'technical_indicators', None)

        if indicators is None:
            indicators = TechnicalIndicators(
                rsi_14=50.0, macd=0.0, macd_signal=0.0, macd_histogram=0.0,
                sma_20=100.0, sma_50=100.0, bb_upper=105.0, bb_lower=95.0, bb_middle=100.0,
                atr_14=2.0, price_change_pct=0.0, current_price=100.0, volume=1000000
            )

        rsi = indicators.rsi_14
        macd = indicators.macd
        macd_sig = indicators.macd_signal
        price = indicators.current_price
        sma_20 = indicators.sma_20
        sma_50 = indicators.sma_50
        bb_upper = indicators.bb_upper
        bb_lower = indicators.bb_lower
        atr = indicators.atr_14
        price_change = indicators.price_change_pct

        # Python-computed signal labels (deterministic)
        rsi_label = "oversold" if rsi < 30 else "overbought" if rsi > 70 else "neutral"
        macd_label = "bullish" if macd > macd_sig else "bearish"
        vs_sma20 = "above" if price > sma_20 else "below"
        vs_sma50 = "above" if price > sma_50 else "below"
        bb_pos = "near_upper" if price >= bb_upper * 0.98 else ("near_lower" if price <= bb_lower * 1.02 else "middle")

        indicator_block = (
            f"RSI(14)={rsi:.2f} ({rsi_label}), "
            f"MACD={macd:.4f} vs signal={macd_sig:.4f} ({macd_label}), "
            f"price ${price:.2f} {vs_sma20} SMA20 ${sma_20:.2f} / {vs_sma50} SMA50 ${sma_50:.2f}, "
            f"BB upper=${bb_upper:.2f} lower=${bb_lower:.2f} ({bb_pos}), "
            f"ATR={atr:.2f}, change={price_change:+.2f}%"
        )

        prompt = f"""Technical Analyst for {ticker}

PRE-COMPUTED INDICATORS (do NOT recalculate):
{indicator_block}

Interpret these technical signals and give a trading recommendation.

Output ONLY valid JSON:
{{
  "recommendation": "BUY" | "SELL" | "HOLD",
  "confidence": 0.0-1.0,
  "reasoning": "Max 500 chars - cite specific RSI/MACD/SMA values",
  "key_evidence": ["RSI evidence", "MACD evidence", "price/MA evidence"]
}}"""

        if self.llm is None:
            return self._python_fallback(ticker, rsi, macd, macd_sig, price, sma_20, sma_50, rsi_label, macd_label, vs_sma20, vs_sma50)

        @retry_on_rate_limit()
        def _invoke(p):
            return self.llm.invoke(p)

        from ..database.db import SQLiteDatabase
        from config_loader import load_models_config

        db = SQLiteDatabase()
        model_used = load_models_config(config_name).get('technical_analyst', self._model)
        provider = get_provider(model_used)

        try:
            t0 = time.time()
            response = _invoke(prompt)
            latency_ms = int((time.time() - t0) * 1000)

            usage = response.usage_metadata or {}
            input_tokens = usage.get('input_tokens', 0)
            output_tokens = usage.get('output_tokens', 0)

            db.log_token_usage(
                cycle_id=cycle_id, config_name=config_name, agent_role='technical_analyst',
                model_used=model_used, provider=provider,
                input_tokens=input_tokens, output_tokens=output_tokens,
                latency_ms=latency_ms, success=1,
            )

            import json as _json, re
            m = re.search(r'\{[^{}]*"recommendation"[^{}]*\}', response.content, re.DOTALL)
            if m:
                d = _json.loads(m.group())
                rec = d.get("recommendation", "HOLD").upper()
                if rec not in ("BUY", "SELL", "HOLD"):
                    rec = "HOLD"
                out = AnalystOutput(
                    recommendation=rec,
                    confidence=float(d.get("confidence", 0.6)),
                    reasoning=str(d.get("reasoning", indicator_block))[:500],
                    key_evidence=list(d.get("key_evidence", []))
                )
                logger.info(f"Technical analysis {ticker}: {out.recommendation}")
                return out
            raise ValueError("No JSON found in LLM response")

        except Exception as e:
            logger.warning(f"Technical analyst LLM failed ({e}), using Python signal fallback")
            try:
                db.log_token_usage(
                    cycle_id=cycle_id, config_name=config_name, agent_role='technical_analyst',
                    model_used=model_used, provider=provider,
                    input_tokens=0, output_tokens=0, latency_ms=0,
                    success=0, error_message=str(e),
                )
            except Exception:
                pass

        return self._python_fallback(ticker, rsi, macd, macd_sig, price, sma_20, sma_50, rsi_label, macd_label, vs_sma20, vs_sma50)

    def _python_fallback(self, ticker, rsi, macd, macd_sig, price, sma_20, sma_50, rsi_label, macd_label, vs_sma20, vs_sma50):
        bull = sum([rsi < 40, macd > macd_sig, price > sma_20, price > sma_50])
        bear = sum([rsi > 60, macd < macd_sig, price < sma_20, price < sma_50])

        if bull >= 3:
            rec, conf = "BUY", 0.65
        elif bear >= 3:
            rec, conf = "SELL", 0.65
        else:
            rec, conf = "HOLD", 0.50

        return AnalystOutput(
            recommendation=rec,
            confidence=conf,
            reasoning=f"Technical analysis for {ticker}: RSI={rsi:.1f} ({rsi_label}), "
                      f"MACD {macd_label}, price {vs_sma20} SMA20. "
                      f"Bull signals={bull}/4, Bear signals={bear}/4.",
            key_evidence=[
                f"RSI(14)={rsi:.1f} → {rsi_label}",
                f"MACD {macd_label} crossover",
                f"Price {vs_sma20} SMA20 and {vs_sma50} SMA50",
            ]
        )
