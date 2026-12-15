"""
skeleton/graph_state.py

Pre-written state schema for Layer 2's LangGraph trading cycle.
This TypedDict flows through every node in the trading graph.
Every field maps to a SQLite column and a Streamlit UI element.

The Engineering Crew receives this file and builds all Layer 2 logic around it.
Do not modify this file without updating the Engineering Crew's prompt.
"""

from typing import TypedDict, Optional, Literal


class ResearchContext(TypedDict):
    """Output of the shared Researcher Agent. Runs once before analyst fan-out."""
    macro_context: str          # broad market/macro summary
    news_headlines: list[str]   # top 5 headlines for this ticker
    company_summary: str        # brief company profile
    sources: list[str]          # URLs fetched
    timestamp: str


class MarketData(TypedDict):
    """
    Raw market data fetched from yfinance.
    ALL indicators computed by pandas-ta (deterministic Python - no LLM).
    This is passed directly to the Technical Analyst for LLM interpretation.
    """
    current_price: float
    price_change_pct_1d: float
    volume: int
    avg_volume_20d: int
    # Indicators computed by pandas-ta - never by LLM
    rsi_14: float
    macd: float
    macd_signal: float
    macd_histogram: float
    ma_20: float
    ma_50: float
    bb_upper: float
    bb_lower: float
    atr_14: float
    # Fundamentals from yfinance
    pe_ratio: Optional[float]
    market_cap_billions: Optional[float]
    sector: str
    # Earnings detection (Finnhub primary, yfinance fallback, headline scan third)
    is_earnings_day: bool
    earnings_context: Literal["calendar", "headlines", "both", "none"]
    timestamp: str
    data_source: Literal["live", "demo"]


class AnalystOutput(TypedDict):
    """Structured output from any specialist analyst agent."""
    agent_name: str
    recommendation: Literal["BUY", "SELL", "HOLD"]
    confidence: float           # 0.0 to 1.0
    summary: str
    evidence: list[str]
    sources: list[str]
    uncertainties: list[str]
    model_used: str
    timestamp: str


class CoordinatorOutput(TypedDict):
    """Coordinator synthesis after receiving all analyst outputs."""
    final_recommendation: Literal["BUY", "SELL", "HOLD"]
    confidence: float
    weights_used: dict
    weight_rationale: str
    agreement_level: Literal["full_agreement", "majority", "conflict"]
    conflict_detected: bool
    conflict_description: Optional[str]
    synthesis: str
    evidence_citations: list[str]
    model_used: str
    timestamp: str


class RiskReviewOutput(TypedDict):
    """Binary risk review. APPROVED means execute. VETOED means skip."""
    decision: Literal["APPROVED", "VETOED"]
    veto_reason: Optional[str]
    rule_violated: Optional[str]
    position_size_pct: float
    sector_concentration_pct: float
    cash_reserve_after_pct: float
    notes: str
    model_used: str
    timestamp: str


class ExecutionResult(TypedDict):
    """Result of deterministic execution node. No LLM involved."""
    executed: bool
    action: Literal["BUY", "SELL", "HOLD"]
    quantity: int
    price: float
    total_value: float
    cash_before: float
    cash_after: float
    portfolio_value_before: float
    portfolio_value_after: float
    timestamp: str


class ReflectionOutput(TypedDict):
    """Post-decision quality review. Logged only - does not feed next cycle."""
    quality_score: Literal["high", "medium", "low"]
    groundedness_score: float
    evidence_coverage: float
    unsupported_claims: list[str]
    strengths: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    model_used: str
    timestamp: str


class TradingCycleState(TypedDict):
    """
    Master state object. Flows through every LangGraph node.
    Fields are None until the corresponding node runs.

    cycle_id format: "cycle_{config_name}_{counter:04d}_{ticker}_{YYYYMMDD}_{HHMM}"
    Example: "cycle_A_0007_AAPL_20250317_1030"
    This format prevents collisions when configs A/B/C share one SQLite DB.
    """
    # Identity
    cycle_id: str
    cycle_number: int
    config_name: str            # "A" | "B" | "C"
    ticker: str
    timestamp_start: str
    demo_mode: bool             # True = replaying demo_data/, False = live market

    # Node outputs (None until that node runs)
    research_context: Optional[ResearchContext]
    market_data: Optional[MarketData]
    news_analyst_output: Optional[AnalystOutput]
    fundamentals_analyst_output: Optional[AnalystOutput]
    technical_analyst_output: Optional[AnalystOutput]
    coordinator_output: Optional[CoordinatorOutput]
    risk_review_output: Optional[RiskReviewOutput]
    execution_result: Optional[ExecutionResult]
    reflection_output: Optional[ReflectionOutput]

    # Error tracking
    errors: list[dict]

    # Outcome
    status: Literal["running", "completed", "vetoed", "failed"]
    timestamp_end: Optional[str]
