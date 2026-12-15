"""
Standalone entry point for running the evaluation and comparison report.
Run from the generated/ directory:
    python run_evaluation.py
    python run_evaluation.py --configs A,B,C
    python run_evaluation.py --output outputs/my_report.md
"""
import argparse
import sys
from pathlib import Path

# Ensure package is importable
sys.path.insert(0, str(Path(__file__).parent))

from equity_trader.evaluation.comparator import ConfigComparator
from equity_trader.evaluation.report_generator import ReportGenerator
from equity_trader.database.db import SQLiteDatabase
import os
from dotenv import load_dotenv

load_dotenv()

def main():
    parser = argparse.ArgumentParser(description="Generate EquityTraderX evaluation report")
    parser.add_argument("--configs", default="A,B,C", help="Comma-separated config names to compare")
    parser.add_argument("--output", default="outputs/comparison_report.md", help="Output file path")
    parser.add_argument("--db", default=None, help="Path to SQLite database (default: from .env or data/equitytraderx.db)")
    args = parser.parse_args()

    configs = [c.strip() for c in args.configs.split(",")]
    db_path = args.db or os.getenv("DB_PATH", "data/equitytraderx.db")

    print(f"Reading from: {db_path}")
    print(f"Comparing configs: {configs}")

    db = SQLiteDatabase(db_path)
    comparator = ConfigComparator(db)
    results = comparator.run_comparison(configs)

    generator = ReportGenerator()
    report = generator.generate(results)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    generator.save_report(report, str(output_path))

    # Also save structured JSON for dashboard consumption
    import json
    from datetime import datetime
    json_path = output_path.parent / "evaluation_report.json"
    json_report = {
        'timestamp': datetime.now().isoformat(),
        'comparison': results,
    }
    json_path.write_text(json.dumps(json_report, indent=2), encoding='utf-8')
    print(f"JSON report saved to: {json_path}")

    print(f"\nReport saved to: {output_path}")
    print("\n--- REPORT PREVIEW (first 50 lines) ---")
    lines = report.split("\n")[:50]
    print("\n".join(lines))

if __name__ == "__main__":
    main()
