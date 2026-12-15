"""Risk Manager - HYBRID: Python rules FIRST, LLM explanation SECOND, Python decision FINAL"""
import time
import logging
from ..graph.state import TradingCycleState, RiskReview
from ..tools.paper_trader import PaperTrader
from ..database.db import SQLiteDatabase
from ..utils.llm_factory import build_llm, get_provider
from ..utils.retry import retry_on_rate_limit

logger = logging.getLogger(__name__)

SECTOR_MAP = {
    'AAPL': 'Big Tech', 'MSFT': 'Big Tech', 'GOOGL': 'Big Tech',
    'AMZN': 'Big Tech', 'NVDA': 'Big Tech',
    'TSLA': 'EV', 'RIVN': 'EV', 'LCID': 'EV',
}

MAX_POSITION_PCT = 0.15   # 15%
MAX_SECTOR_PCT   = 0.40   # 40%
MIN_CASH_PCT     = 0.05   # 5%


class RiskManager:
    def __init__(self, config_name: str, model: str = "claude-sonnet-4-6"):
        from dotenv import load_dotenv
        load_dotenv()
        self.config_name = config_name
        self._model = model
        self.llm = None
        try:
            self.llm = build_llm(model)
        except Exception:
            pass
        try:
            self.db = SQLiteDatabase()
            self.paper_trader = PaperTrader(config_name, self.db)
        except Exception as e:
            logger.warning(f"RiskManager could not init PaperTrader: {e}")
            self.paper_trader = None

    def review(self, state: TradingCycleState) -> RiskReview:
        """Python checks 3 rules first, then LLM writes explanation only.
        Python decision ALWAYS overwrites LLM decision field."""
        ticker = state['ticker']
        sector = SECTOR_MAP.get(ticker, 'Unknown')
        cycle_id = state.get('cycle_id', 'unknown')
        config_name = state.get('config_name', self.config_name)

        # --- PYTHON RULES (authoritative) ---
        if self.paper_trader is not None:
            portfolio_value = self.paper_trader.get_portfolio_value()
            existing_pct    = self.paper_trader.get_current_positions_pct(ticker)
            sector_pct      = self.paper_trader.get_sector_exposure_pct(sector)
            cash_pct        = self.paper_trader.get_cash_ratio()
        else:
            portfolio_value = 100000.0
            existing_pct, sector_pct, cash_pct = 0.0, 0.0, 1.0

        proposed_trade_value = portfolio_value * 0.10
        projected_pct = existing_pct + (proposed_trade_value / portfolio_value) if portfolio_value > 0 else existing_pct

        position_check = projected_pct <= MAX_POSITION_PCT + 1e-9
        sector_check   = sector_pct   <= MAX_SECTOR_PCT
        cash_check     = cash_pct     >= MIN_CASH_PCT
        all_pass       = position_check and sector_check and cash_check

        # --- LLM explanation (non-authoritative) ---
        explanation = self._generate_explanation(
            ticker, projected_pct, sector_pct, cash_pct,
            position_check, sector_check, cash_check, all_pass,
            cycle_id=cycle_id, config_name=config_name,
        )

        # --- Python decision ALWAYS overwrites ---
        decision = "APPROVED" if all_pass else "VETOED"

        logger.info(
            f"RiskManager {ticker}: {decision} "
            f"(projected_pos={projected_pct:.1%}, sector={sector_pct:.1%}, cash={cash_pct:.1%})"
        )
        return RiskReview(
            decision=decision,
            explanation=explanation,
            position_check=position_check,
            sector_check=sector_check,
            cash_check=cash_check,
            current_portfolio_value=portfolio_value,
            proposed_trade_value=proposed_trade_value,
        )

    def _generate_explanation(
        self, ticker, position_pct, sector_pct, cash_pct,
        position_check, sector_check, cash_check, all_pass,
        cycle_id: str = 'unknown', config_name: str = 'A',
    ) -> str:
        """LLM writes the explanation text; Python decision is not determined here."""
        issues = []
        if not position_check:
            issues.append(f"position {position_pct:.1%} exceeds {MAX_POSITION_PCT:.0%} limit")
        if not sector_check:
            issues.append(f"sector exposure {sector_pct:.1%} exceeds {MAX_SECTOR_PCT:.0%} limit")
        if not cash_check:
            issues.append(f"cash ratio {cash_pct:.1%} below {MIN_CASH_PCT:.0%} minimum")

        fallback = (
            f"All risk checks passed for {ticker}. "
            f"Position={position_pct:.1%}, sector={sector_pct:.1%}, cash={cash_pct:.1%}."
            if all_pass else
            f"Trade vetoed for {ticker}: {'; '.join(issues)}."
        )

        if self.llm is None:
            return fallback

        from config_loader import load_models_config
        model_used = load_models_config(config_name).get('risk_manager', self._model)
        provider = get_provider(model_used)
        db = SQLiteDatabase()

        @retry_on_rate_limit()
        def _invoke(p):
            return self.llm.invoke(p)

        try:
            prompt = (
                f"You are a risk manager explaining a trade decision for {ticker}.\n"
                f"Position: {position_pct:.1%} (limit {MAX_POSITION_PCT:.0%}) → {'PASS' if position_check else 'FAIL'}\n"
                f"Sector: {sector_pct:.1%} (limit {MAX_SECTOR_PCT:.0%}) → {'PASS' if sector_check else 'FAIL'}\n"
                f"Cash: {cash_pct:.1%} (min {MIN_CASH_PCT:.0%}) → {'PASS' if cash_check else 'FAIL'}\n"
                f"Decision: {'APPROVED' if all_pass else 'VETOED'}\n\n"
                f"Write a concise 1-2 sentence explanation (max 200 chars) of this decision."
            )
            t0 = time.time()
            response = _invoke(prompt)
            latency_ms = int((time.time() - t0) * 1000)

            usage = response.usage_metadata or {}
            input_tokens = usage.get('input_tokens', 0)
            output_tokens = usage.get('output_tokens', 0)

            db.log_token_usage(
                cycle_id=cycle_id, config_name=config_name, agent_role='risk_manager',
                model_used=model_used, provider=provider,
                input_tokens=input_tokens, output_tokens=output_tokens,
                latency_ms=latency_ms, success=1,
            )

            return str(response.content)[:1000]

        except Exception as e:
            logger.warning(f"RiskManager LLM explanation failed: {e}")
            try:
                db.log_token_usage(
                    cycle_id=cycle_id, config_name=config_name, agent_role='risk_manager',
                    model_used=model_used, provider=provider,
                    input_tokens=0, output_tokens=0, latency_ms=0,
                    success=0, error_message=str(e),
                )
            except Exception:
                pass
            return fallback
