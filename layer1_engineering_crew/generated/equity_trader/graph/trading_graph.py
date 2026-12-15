"""TradingGraph - 11-node LangGraph StateGraph with parallel analyst fan-out"""
import logging
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from .state import TradingCycleState
from .nodes import (
    ticker_selector,
    data_gatherer,
    news_analyst_node,
    fundamentals_analyst_node,
    technical_analyst_node,
    analyst_merge,
    coordinator_node,
    risk_manager_node,
    execution_node,
    reflection_node,
    cycle_logger,
)

logger = logging.getLogger(__name__)


def _route_after_risk(state: TradingCycleState) -> str:
    """Both APPROVED and VETOED paths run through reflection before cycle_logger."""
    return "reflection"


def build_trading_graph():
    """Assemble the full 11-node LangGraph StateGraph.

    Flow:
      ticker_selector → data_gatherer
        → news_analyst    ┐
        → fund_analyst    ├→ analyst_merge → coordinator → risk_manager
        → tech_analyst    ┘
      risk_manager → execution → reflection → cycle_logger → END
    """
    graph = StateGraph(TradingCycleState)

    # Register all 11 nodes
    graph.add_node("ticker_selector",        ticker_selector)
    graph.add_node("data_gatherer",          data_gatherer)
    graph.add_node("news_analyst",           news_analyst_node)
    graph.add_node("fundamentals_analyst",   fundamentals_analyst_node)
    graph.add_node("technical_analyst",      technical_analyst_node)
    graph.add_node("analyst_merge",          analyst_merge)
    graph.add_node("coordinator",            coordinator_node)
    graph.add_node("risk_manager",           risk_manager_node)
    graph.add_node("execution",              execution_node)
    graph.add_node("reflection",             reflection_node)
    graph.add_node("cycle_logger",           cycle_logger)

    # Entry point
    graph.set_entry_point("ticker_selector")

    # Linear flow: ticker → gather
    graph.add_edge("ticker_selector", "data_gatherer")

    # Parallel fan-out: data_gatherer → 3 analyst nodes
    # (LangGraph 0.1.x executes multiple outgoing edges; each returns a partial state patch)
    graph.add_edge("data_gatherer", "news_analyst")
    graph.add_edge("data_gatherer", "fundamentals_analyst")
    graph.add_edge("data_gatherer", "technical_analyst")

    # analyst_merge barrier: waits for all 3, fills defaults for any that failed
    graph.add_edge("news_analyst",          "analyst_merge")
    graph.add_edge("fundamentals_analyst",  "analyst_merge")
    graph.add_edge("technical_analyst",     "analyst_merge")

    # Sequential from merge onwards
    graph.add_edge("analyst_merge",  "coordinator")
    graph.add_edge("coordinator",    "risk_manager")

    # Both APPROVED and VETOED run through execution then reflection
    graph.add_edge("risk_manager", "execution")
    graph.add_edge("execution",    "reflection")
    graph.add_edge("reflection",   "cycle_logger")
    graph.add_edge("cycle_logger", END)

    compiled = graph.compile()
    logger.info("TradingGraph compiled: 11 nodes, parallel analyst fan-out")
    return compiled


class TradingGraph:
    """Wrapper that holds the compiled graph and provides run_cycle()."""

    def __init__(self, config_name: str, demo_mode: bool = False):
        self.config_name = config_name
        self.demo_mode   = demo_mode
        self._graph      = build_trading_graph()

    def run_cycle(self) -> Dict[str, Any]:
        """Execute one full trading cycle and return the final state."""
        initial_state: Dict[str, Any] = {
            'config_name':  self.config_name,
            'cycle_id':     '',
            'cycle_counter': 0,
            'ticker':       '',
            'timestamp':    '',
            'demo_mode':    self.demo_mode,
            'errors':       [],
        }
        try:
            final_state = self._graph.invoke(initial_state)
            logger.info(
                f"Cycle complete: {final_state.get('cycle_id')} → "
                f"{getattr(final_state.get('coordinator_output'), 'recommendation', 'N/A')}"
            )
            return final_state
        except Exception as e:
            logger.error(f"TradingGraph cycle failed: {e}")
            return {**initial_state, 'errors': [str(e)]}
