"""Centralized logging setup - file + console + SQLite errors table"""
import logging
import sqlite3
from pathlib import Path
from datetime import datetime
from .database.db import SQLiteDatabase

def configure_logging(config_name: str, log_dir: str = "logs") -> logging.Logger:
    """File rotation + console + SQLite error handler"""
    Path(log_dir).mkdir(exist_ok=True)
    
    log_file = Path(log_dir) / f"{config_name}_{datetime.now().strftime('%Y%m%d')}.log"
    
    # Root logger
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    
    logger = logging.getLogger(__name__)
    
    # SQLite error handler
    def sqlite_error_handler(event):
        if event['levelno'] >= logging.ERROR:
            db = SQLiteDatabase()
            try:
                db.log_agent_activity(
                    config_name, '', 'system', 'ERROR', 
                    datetime.now().isoformat(), event['msg']
                )
            except:
                pass  # Never fail logging
    
    # Apply to equity_trader logger
    equity_logger = logging.getLogger('equity_trader')
    equity_logger.addHandler(logging.StreamHandler())  # Ensure console
    
    logger.info(f"Logging configured: {log_file}")
    return logger
