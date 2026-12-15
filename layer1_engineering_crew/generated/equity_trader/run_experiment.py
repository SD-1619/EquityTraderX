"""Run A/B/C experiments sequentially per blueprint"""
import argparse
import logging
from equity_trader.graph.trading_graph import TradingGraph
from equity_trader.database.db import SQLiteDatabase
from equity_trader.evaluation.report_generator import ReportGenerator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_experiment(configs: list[str], cycles_per_config: int = 20):
    db = SQLiteDatabase()
    report_gen = ReportGenerator(db)
    
    for config in configs:
        logger.info(f"Running experiment for config {config} ({cycles_per_config} cycles)")
        
        graph = TradingGraph(config, demo_mode=True)  # Demo for consistency
        
        for i in range(cycles_per_config):
            result = graph.run_cycle()
            logger.info(f"  Cycle {i+1}/20 complete: {result['cycle_id']}")
    
    logger.info("All experiments complete - generating report")
    report_gen.generate_report(f"experiment_report_{'_'.join(configs)}.json")

if __name__ == "__main__":
    parser = argparse.ArgumentParser("EquityTraderX Experiment Runner")
    parser.add_argument("--configs", nargs='+', default=['A', 'B', 'C'], 
                       choices=['A', 'B', 'C'], help="Configs to run")
    parser.add_argument("--cycles", type=int, default=20, help="Cycles per config")
    
    args = parser.parse_args()
    run_experiment(args.configs, args.cycles)
