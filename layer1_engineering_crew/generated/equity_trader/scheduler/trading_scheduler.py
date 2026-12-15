"""TradingScheduler - 3 staggered CronTrigger jobs (A/:00, B/:20, C/:40)"""
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import List
import json
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from ..database.db import SQLiteDatabase

logger = logging.getLogger(__name__)

# Minutes offset per config for the staggered schedule
_CONFIG_MINUTE = {'A': 0, 'B': 20, 'C': 40}


def run_trading_cycle(config_name: str, demo_mode: bool = False) -> None:
    """Load models for config_name, then execute one trading cycle."""
    from config_loader import load_models_config
    from ..graph.trading_graph import TradingGraph

    try:
        load_models_config(config_name)  # validates config exists
        graph = TradingGraph(config_name, demo_mode=demo_mode)
        result = graph.run_cycle()
        _write_heartbeat(config_name, 'running', result.get('cycle_id', ''))
        logger.info(f"[Config {config_name}] Cycle complete: {result.get('cycle_id')}")
    except Exception as e:
        logger.error(f"[Config {config_name}] Cycle failed: {e}")
        _write_heartbeat(config_name, 'error', '')


def _write_heartbeat(config_name: str, status: str, last_cycle: str) -> None:
    control_file = Path("data/control.json")
    control_file.parent.mkdir(exist_ok=True)

    control_data = {}
    if control_file.exists():
        try:
            control_data = json.loads(control_file.read_text())
        except Exception:
            pass

    control_data[config_name] = {
        'status': status,
        'last_cycle': last_cycle,
        'timestamp': datetime.now().isoformat()
    }
    control_file.write_text(json.dumps(control_data, indent=2))


class TradingScheduler:
    """Registers CronTrigger jobs - one per requested config - staggered by 20 min."""

    def __init__(self, configs_to_run: List[str] = None, demo_mode: bool = False):
        self.configs_to_run = configs_to_run or ['A', 'B', 'C']
        self.demo_mode = demo_mode
        self.scheduler = BackgroundScheduler(timezone="US/Eastern")
        self.is_running = False

    def start(self) -> None:
        """Register jobs, start the background scheduler, then block until stop() is called."""
        if self.is_running:
            return

        for cfg in self.configs_to_run:
            minute = _CONFIG_MINUTE.get(cfg, 0)
            _demo = self.demo_mode  # capture for closure
            self.scheduler.add_job(
                lambda c=cfg, d=_demo: run_trading_cycle(c, d),
                trigger=CronTrigger(
                    minute=minute, hour='10-15', day_of_week='mon-fri',
                    timezone='US/Eastern'
                ),
                id=f'trading_cycle_{cfg}',
                replace_existing=True,
            )
            logger.info(f"Registered Config {cfg} at :{minute:02d} ET (Mon-Fri 10-15)")

        self.scheduler.start()
        self.is_running = True

        for cfg in self.configs_to_run:
            _write_heartbeat(cfg, 'running', '')

        stagger_str = ', '.join(
            f"{c}@:{_CONFIG_MINUTE.get(c, 0):02d}" for c in self.configs_to_run
        )
        logger.info(f"TradingScheduler started: {stagger_str} (ET, Mon-Fri 10-15)")

        # Block until stop() is called or KeyboardInterrupt propagates to caller
        try:
            while self.is_running:
                time.sleep(1)
        except (KeyboardInterrupt, SystemExit):
            self.stop()
            raise

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        self.is_running = False
        for cfg in self.configs_to_run:
            _write_heartbeat(cfg, 'stopped', '')
        logger.info("TradingScheduler stopped")
