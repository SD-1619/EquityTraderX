#!/usr/bin/env python3
"""EquityTraderX CLI entrypoint"""
import sys
import argparse
import logging
import yaml
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env", override=True)

# Ensure the generated/ directory is on sys.path when run directly
_generated_dir = Path(__file__).parent.parent
if str(_generated_dir) not in sys.path:
    sys.path.insert(0, str(_generated_dir))

from equity_trader.graph.trading_graph import TradingGraph
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="EquityTraderX Layer 2")
    parser.add_argument("--config", choices=['A', 'B', 'C'], required=False,
                        help="Config A/B/C. If omitted, runs all 3 with staggered scheduler.")
    parser.add_argument("--mode", choices=['live', 'demo'], default='live')
    parser.add_argument("--single-cycle", action='store_true')
    parser.add_argument("--skip-health-check", action='store_true')
    args = parser.parse_args()

    demo_mode = args.mode == 'demo'

    # Determine which configs to run
    if args.config:
        configs_to_run = [args.config]
    else:
        configs_to_run = ['A', 'B', 'C']

    logger.info(
        f"Starting EquityTraderX configs={configs_to_run} in {args.mode.upper()} mode"
    )

    # Load models config
    config_file = Path(__file__).parent.parent / "config" / "models.yaml"
    try:
        with open(config_file) as f:
            models_config = yaml.safe_load(f)
    except Exception as e:
        logger.error(f"Could not load models.yaml: {e}")
        sys.exit(1)

    # Health check - always pass the actual list, never None
    if not args.skip_health_check:
        from equity_trader.utils.health_check import run_health_check
        ok = run_health_check(configs_to_run, models_config)
        if not ok:
            logger.error("Health check failed - aborting")
            sys.exit(1)

    # Single cycle mode (requires --config)
    if args.single_cycle:
        if not args.config:
            logger.error("--single-cycle requires --config A, B, or C")
            sys.exit(1)
        graph = TradingGraph(args.config, demo_mode)
        result = graph.run_cycle()
        logger.info(f"Single cycle complete: {result['cycle_id']}")
        return

    # Multi-config staggered scheduler mode
    if len(configs_to_run) > 1:
        from equity_trader.scheduler.trading_scheduler import TradingScheduler
        scheduler = TradingScheduler(configs_to_run, demo_mode)
        logger.info(f"Starting staggered scheduler for configs: {configs_to_run}")
        logger.info("Config A fires at :00, Config B at :20, Config C at :40")
        logger.info("Press Ctrl+C to stop")
        try:
            scheduler.start()
        except KeyboardInterrupt:
            scheduler.stop()
            logger.info("Scheduler stopped")
        return

    # Single config continuous loop mode
    graph = TradingGraph(args.config, demo_mode)
    logger.info(f"Starting continuous trading for Config {args.config} (Ctrl+C to stop)")
    try:
        while True:
            result = graph.run_cycle()
            logger.info(f"Cycle complete, waiting 60s...")
            import time
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("Trading stopped")


if __name__ == "__main__":
    main()
