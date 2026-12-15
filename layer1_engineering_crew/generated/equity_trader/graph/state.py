"""TradingCycleState TypedDict - DO NOT MODIFY. Structural contract from skeleton/graph_state.py"""
from typing import TypedDict, List, Dict, Any, Optional, Annotated
from operator import add
from pydantic import BaseModel, Field
import datetime

class TechnicalIndicators(BaseModel):
    rsi_14: float = Field(..., description="RSI(14)")
    macd: float = Field(..., description="MACD line")
    macd_signal: float = Field(..., description="MACD signal line")
    macd_histogram: float = Field(..., description="MACD histogram")
    sma_20: float = Field(..., description="SMA(20)")
    sma_50: float = Field(..., description="SMA(50)")
    bb_upper: float = Field(..., description="Bollinger Bands upper")
    bb_lower: float = Field(..., description="Bollinger Bands lower")
    bb_middle: float = Field(..., description="Bollinger Bands middle")
    atr_14: float = Field(..., description="ATR(14)")
    price_change_pct: float = Field(..., description="Price change %")
    current_price: float = Field(..., description="Current price")
    volume: int = Field(..., description="Volume")

class ResearchContext(BaseModel):
    headlines: List[str] = Field(default_factory=list)
    urls: List[str] = Field(default_factory=list)
    earnings_context: str = Field(default="none", description="'calendar' | 'headlines' | 'both' | 'none'")
    macro_overview: str = Field(default="")

class MarketData(BaseModel):
    ohlcv: Optional[Dict[str, Any]] = None
    technical_indicators: TechnicalIndicators = Field(default_factory=TechnicalIndicators)

class AnalystOutput(BaseModel):
    recommendation: str = Field(..., description="BUY | SELL | HOLD")
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasoning: str = Field(..., max_length=2000)
    key_evidence: List[str] = Field(default_factory=list)

class CoordinatorOutput(BaseModel):
    recommendation: str = Field(..., description="BUY | SELL | HOLD")
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasoning: str = Field(..., max_length=2000)
    weights: Dict[str, float] = Field(...)  # {'news': 0.33, 'fundamentals': 0.33, 'technical': 0.34}
    analyst_consensus: str = Field(...)  # "2 BUY 1 HOLD" etc.

class RiskReview(BaseModel):
    decision: str = Field(..., description="APPROVED | VETOED")
    explanation: str = Field(..., max_length=1000)
    position_check: bool = Field(...)
    sector_check: bool = Field(...)
    cash_check: bool = Field(...)
    current_portfolio_value: float = Field(...)
    proposed_trade_value: float = Field(...)

class ExecutionResult(BaseModel):
    action: str = Field(..., description="BUY | SELL | HOLD")
    ticker: str = Field(...)
    quantity: int = Field(...)
    price: float = Field(...)
    total_value: float = Field(...)
    new_portfolio_value: float = Field(...)

class ReflectionOutput(BaseModel):
    groundedness_score: float = Field(..., ge=0.0, le=10.0)
    evidence_coverage: float = Field(..., ge=0.0, le=10.0)
    unsupported_claims: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    overall_quality: str = Field(..., max_length=500)

class TradingCycleState(TypedDict):
    config_name: str
    cycle_id: str
    cycle_counter: int
    ticker: str
    timestamp: str
    demo_mode: bool
    
    research_context: ResearchContext
    market_data: MarketData
    errors: Annotated[list, add]
    
    news_analyst_output: AnalystOutput
    fundamentals_analyst_output: AnalystOutput
    technical_analyst_output: AnalystOutput
    
    coordinator_output: CoordinatorOutput
    risk_manager_output: RiskReview
    execution_result: ExecutionResult
    reflection_output: ReflectionOutput
