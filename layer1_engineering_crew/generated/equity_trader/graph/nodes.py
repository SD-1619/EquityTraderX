"""11 LangGraph nodes per Sangram's blueprint - partial state patches"""
import logging
from typing import Dict, Any
from datetime import datetime
import yaml
from pathlib import Path
from langgraph.graph import MessagesState, StateGraph
from .state import TradingCycleState, AnalystOutput, CoordinatorOutput, RiskReview, ExecutionResult, ReflectionOutput
from ..database.db import SQLiteDatabase
from ..tools.paper_trader import PaperTrader
from ..tools.market_data_fetcher import MarketDataFetcher
from ..researcher.researcher_agent import ResearcherAgent
from ..agents.news_analyst import NewsAnalyst
from ..agents.fundamentals_analyst import FundamentalsAnalyst
from ..agents.technical_analyst import TechnicalAnalyst
from ..agents.coordinator import Coordinator
from ..agents.risk_manager import RiskManager
from ..agents.reflection_agent import ReflectionAgent

logger = logging.getLogger(__name__)


def _get_model(config_name: str, agent_role: str, default: str = "claude-sonnet-4-6") -> str:
    """Look up the model for a given agent role from models.yaml."""
    try:
        from config_loader import load_models_config
        models = load_models_config(config_name)
        return models.get(agent_role, models.get('default', default))
    except Exception:
        return default


def load_config(config_name: str) -> Dict[str, Any]:
    with open(f"generated/config/{config_name.lower()}.yaml", 'r') as f:
        return yaml.safe_load(f)

WATCHLIST = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'TSLA', 'RIVN', 'LCID']

def ticker_selector(state: TradingCycleState) -> Dict[str, Any]:
    """Step 1: Deterministic ticker rotation per config cycle_counter"""
    db = SQLiteDatabase()
    cycle_counter = db.get_cycle_counter(state['config_name'])
    ticker_idx = cycle_counter % len(WATCHLIST)
    ticker = WATCHLIST[ticker_idx]
    
    now = datetime.now()
    cycle_id = f"cycle_{state['config_name']}_{cycle_counter:04d}_{ticker}_{now.strftime('%Y%m%d_%H%M')}"
    
    timestamp = now.isoformat()
    db.log_agent_activity(state['config_name'], cycle_id, "ticker_selector", "selected_ticker", timestamp, f"{ticker} (#{cycle_counter})")
    
    db.increment_cycle_counter(state['config_name'])
    
    logger.info(f"Cycle {cycle_id}: {ticker}")
    return {'cycle_id': cycle_id, 'ticker': ticker, 'cycle_counter': cycle_counter, 'timestamp': timestamp}

def data_gatherer(state: TradingCycleState) -> Dict[str, Any]:
    """Step 2: Researcher + MarketDataFetcher"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    ticker = state['ticker']
    timestamp = datetime.now().isoformat()
    
    # Part A: LLM Researcher
    researcher = ResearcherAgent()
    research_context = researcher.gather_research(ticker, state['demo_mode'])
    
    # Part B: Deterministic MarketData
    fetcher = MarketDataFetcher()
    market_data = {
        'technical_indicators': fetcher.get_technical_indicators(ticker, state['demo_mode'])
    }
    
    db.log_agent_activity(state['config_name'], cycle_id, "data_gatherer", "research_complete", timestamp)
    
    return {
        'research_context': research_context,
        'market_data': market_data,
        'errors': []
    }

def news_analyst_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 3: Parallel LLM analyst - PARTIAL state patch"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        analyst = NewsAnalyst(model=_get_model(state['config_name'], 'news_analyst'))
        output = analyst.analyze(state)
        db.log_agent_activity(state['config_name'], cycle_id, "news_analyst", "analysis_complete", timestamp)
        return {'news_analyst_output': output, 'errors': []}
    except Exception as e:
        error_output = AnalystOutput(
            recommendation="HOLD", confidence=0.0,
            reasoning=f"Analysis failed: {str(e)}", key_evidence=[]
        )
        db.log_agent_activity(state['config_name'], cycle_id, "news_analyst", "analysis_failed", timestamp, str(e))
        return {'news_analyst_output': error_output, 'errors': [str(e)]}

def fundamentals_analyst_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 3: Parallel LLM analyst - PARTIAL state patch"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        analyst = FundamentalsAnalyst(model=_get_model(state['config_name'], 'fundamentals_analyst'))
        output = analyst.analyze(state)
        db.log_agent_activity(state['config_name'], cycle_id, "fundamentals_analyst", "analysis_complete", timestamp)
        return {'fundamentals_analyst_output': output, 'errors': []}
    except Exception as e:
        error_output = AnalystOutput(
            recommendation="HOLD", confidence=0.0,
            reasoning=f"Analysis failed: {str(e)}", key_evidence=[]
        )
        db.log_agent_activity(state['config_name'], cycle_id, "fundamentals_analyst", "analysis_failed", timestamp, str(e))
        return {'fundamentals_analyst_output': error_output, 'errors': [str(e)]}

def technical_analyst_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 3: HYBRID analyst - PARTIAL state patch"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        analyst = TechnicalAnalyst(model=_get_model(state['config_name'], 'technical_analyst'))
        output = analyst.analyze(state)
        db.log_agent_activity(state['config_name'], cycle_id, "technical_analyst", "analysis_complete", timestamp)
        return {'technical_analyst_output': output, 'errors': []}
    except Exception as e:
        error_output = AnalystOutput(
            recommendation="HOLD", confidence=0.0,
            reasoning=f"Analysis failed: {str(e)}", key_evidence=[]
        )
        db.log_agent_activity(state['config_name'], cycle_id, "technical_analyst", "analysis_failed", timestamp, str(e))
        return {'technical_analyst_output': error_output, 'errors': [str(e)]}

def analyst_merge(state: TradingCycleState) -> Dict[str, Any]:
    """Step 4: Barrier - fills HOLD defaults for missing analysts"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    # Fill defaults for missing/failed analysts
    def get_analyst_output(key: str) -> AnalystOutput:
        output = state.get(key)
        if not output or not isinstance(output, AnalystOutput):
            logger.warning(f"Missing {key}, filling HOLD default")
            return AnalystOutput(
                recommendation="HOLD", confidence=0.0,
                reasoning="No analysis available", key_evidence=[]
            )
        return output
    
    merged = {
        'news_analyst_output': get_analyst_output('news_analyst_output'),
        'fundamentals_analyst_output': get_analyst_output('fundamentals_analyst_output'),
        'technical_analyst_output': get_analyst_output('technical_analyst_output')
    }
    
    status = f"merged 3/3 analysts"
    db.log_agent_activity(state['config_name'], cycle_id, "analyst_merge", "merge_complete", timestamp, status)
    logger.info(f"Analyst merge {cycle_id}: {status}")
    return merged

def coordinator_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 5: LLM coordinator with dynamic weighting"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        coordinator = Coordinator()
        output = coordinator.synthesize(state)
        db.save_coordinator_output(state['config_name'], cycle_id, output.dict())
        db.log_agent_activity(state['config_name'], cycle_id, "coordinator", "synthesis_complete", timestamp)
        return {'coordinator_output': output}
    except Exception as e:
        error_output = CoordinatorOutput(
            recommendation="HOLD", confidence=0.0,
            reasoning=f"Synthesis failed: {str(e)}",
            weights={'news': 0.33, 'fundamentals': 0.33, 'technical': 0.34},
            analyst_consensus="ERROR"
        )
        db.log_agent_activity(state['config_name'], cycle_id, "coordinator", "synthesis_failed", timestamp, str(e))
        return {'coordinator_output': error_output}

def risk_manager_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 6: HYBRID - Python rules FIRST, LLM explanation SECOND, Python decision FINAL"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        risk_manager = RiskManager(state['config_name'])
        output = risk_manager.review(state)
        db.save_risk_review(state['config_name'], cycle_id, output.dict())
        db.log_agent_activity(state['config_name'], cycle_id, "risk_manager", output.decision.lower(), timestamp)
        return {'risk_manager_output': output}
    except Exception as e:
        error_output = RiskReview(
            decision="VETOED", explanation=f"Risk review failed: {str(e)}",
            position_check=False, sector_check=False, cash_check=False,
            current_portfolio_value=0.0, proposed_trade_value=0.0
        )
        db.log_agent_activity(state['config_name'], cycle_id, "risk_manager", "review_failed", timestamp, str(e))
        return {'risk_manager_output': error_output}

def execution_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 7: Deterministic execution (APPROVED only)"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    if state['risk_manager_output'].decision != "APPROVED":
        logger.warning(f"Skipping execution for vetoed cycle {cycle_id}")
        return {}
    
    try:
        trader = PaperTrader(state['config_name'], db)
        coord = state['coordinator_output']
        
        price = state['market_data']['technical_indicators'].current_price
        trader.mark_to_market({state['ticker']: price})
        portfolio_value = trader.get_portfolio_value()
        quantity = max(1, int((portfolio_value * 0.10) / price))  # 10% position sizing
        
        if coord.recommendation == "BUY":
            result = trader.buy(state['ticker'], quantity, price, cycle_id)
        elif coord.recommendation == "SELL":
            result = trader.sell(state['ticker'], quantity, price, cycle_id)
        else:  # HOLD
            result = ExecutionResult(
                action="HOLD", ticker=state['ticker'], quantity=0, price=price,
                total_value=0.0, new_portfolio_value=portfolio_value
            )
        
        snapshot = trader.get_portfolio_snapshot(cycle_id)
        db.save_portfolio_snapshot(state['config_name'], cycle_id, snapshot)
        
        db.log_agent_activity(state['config_name'], cycle_id, "execution", result.action, timestamp, f"qty={result.quantity}")
        logger.info(f"Execution {cycle_id}: {result.action} {result.quantity} {state['ticker']}")
        
        return {'execution_result': result}
    except Exception as e:
        logger.error(f"Execution failed for {cycle_id}: {e}")
        hold_result = ExecutionResult(
            action="HOLD", ticker=state['ticker'], quantity=0, price=0.0,
            total_value=0.0, new_portfolio_value=0.0
        )
        return {'execution_result': hold_result}

def reflection_node(state: TradingCycleState) -> Dict[str, Any]:
    """Step 8: LLM reflection (BOTH approved AND vetoed paths)"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        reflector = ReflectionAgent(model=_get_model(state['config_name'], 'reflection_agent'))
        output = reflector.reflect(state)
        db.save_reflection(state['config_name'], cycle_id, output.dict())
        db.log_agent_activity(state['config_name'], cycle_id, "reflection", "complete", timestamp)
        return {'reflection_output': output}
    except Exception as e:
        error_output = ReflectionOutput(
            groundedness_score=0.0, evidence_coverage=0.0,
            unsupported_claims=[], suggestions=[f"Reflection failed: {str(e)}"],
            overall_quality="ERROR"
        )
        db.log_agent_activity(state['config_name'], cycle_id, "reflection", "failed", timestamp, str(e))
        return {'reflection_output': error_output}

def cycle_logger(state: TradingCycleState) -> Dict[str, Any]:
    """Step 9: Write everything to DB"""
    db = SQLiteDatabase()
    cycle_id = state['cycle_id']
    timestamp = datetime.now().isoformat()
    
    try:
        # Save cycle record
        cycle_data = {
            'config_name': state['config_name'],
            'cycle_id': cycle_id,
            'cycle_counter': state['cycle_counter'],
            'ticker': state['ticker'],
            'timestamp': state['timestamp']
        }
        db.save_cycle(cycle_data)
        
        # Save analysts (if not already saved by merge)
        for analyst in ['news', 'fundamentals', 'technical']:
            output = state.get(f"{analyst}_analyst_output")
            if output:
                db.save_analyst_output(state['config_name'], cycle_id, analyst, output.dict())
        
        db.log_agent_activity(state['config_name'], cycle_id, "cycle_logger", "complete", timestamp, "all data persisted")
        logger.info(f"Cycle {cycle_id} fully logged")
        
    except Exception as e:
        logger.error(f"Cycle logger failed for {cycle_id}: {e}")
        db.log_agent_activity(state['config_name'], cycle_id, "cycle_logger", "failed", timestamp, str(e))
    
    return {}  # End of cycle
