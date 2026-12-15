"""
engineering_crew/main.py

Entry point for the EquityTraderX Engineering Crew.

Usage:
    python -m engineering_crew.main            # run the crew
    python -m engineering_crew.main --dry-run  # print prompt only, do not run

What this does:
    Runs a CrewAI team of 5 specialist agents that collaboratively generate
    the complete Layer 2 EquityTraderX trading platform. All output is written
    to layer1_engineering_crew/generated/ for human review before use.

After this runs:
    1. Review generated/ carefully
    2. Check generated/INTEGRATION_NOTES.md for any issues flagged by the crew
    3. Run the Layer 2 tests: pytest generated/tests/ -v -m "not live and not integration"
    4. If tests pass, copy generated/ contents to your Layer 2 project directory
"""

import argparse
import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

REQUIRED_KEYS = {
    "XAI_API_KEY": "Lead agent (Sangram, Grok xai/grok-4-1-fast-non-reasoning)",
    "OPENAI_API_KEY": "Memory embedder (text-embedding-3-small)",
    "ANTHROPIC_API_KEY": "Backend/Frontend/DevOps agents (Claude Sonnet 4.6)",
    "GOOGLE_API_KEY": "Test agent (Neha, Gemini 2.5 Pro)",
}


def validate_env() -> None:
    """Check all required API keys are present. Raise with full list if any missing."""
    missing = {
        key: desc
        for key, desc in REQUIRED_KEYS.items()
        if not os.getenv(key)
    }
    if missing:
        lines = [f"  {key}: needed for {desc}" for key, desc in missing.items()]
        raise EnvironmentError(
            "Missing required API keys:\n" + "\n".join(lines) +
            "\n\nCopy .env.example to .env and fill in the missing values."
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EquityTraderX Engineering Crew - generates Layer 2"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the MASTER_BUILD_PROMPT and exit without running the crew",
    )
    args = parser.parse_args()

    Path("logs").mkdir(exist_ok=True)

    if args.dry_run:
        from .prompt import MASTER_BUILD_PROMPT
        print("=" * 70)
        print("DRY RUN - MASTER_BUILD_PROMPT (crew will not execute)")
        print("=" * 70)
        print(MASTER_BUILD_PROMPT)
        return

    try:
        validate_env()
    except EnvironmentError as e:
        logger.error(str(e))
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("EquityTraderX Engineering Crew starting")
    logger.info("Agents: Sangram (Grok), Vaishnavi (Claude), Harsita (Claude),")
    logger.info("        Siddhi (Claude), Neha (Gemini)")
    logger.info("Tasks: Architecture → Backend → Frontend → DevOps → Tests → Review")
    logger.info("Output: layer1_engineering_crew/generated/")
    logger.info("Log:    logs/engineering_crew_run.log")
    logger.info("Estimated time: 15–30 minutes")
    logger.info("=" * 60)

    from .crew import build_crew
    crew = build_crew()

    try:
        result = crew.kickoff()

        logger.info("=" * 60)
        logger.info("Engineering Crew completed successfully")
        logger.info("=" * 60)
        logger.info("")
        logger.info("NEXT STEPS:")
        logger.info("1. Review layer1_engineering_crew/generated/")
        logger.info("2. Read generated/INTEGRATION_NOTES.md for any issues")
        logger.info("3. Run: pytest generated/tests/ -v -m 'not live and not integration'")
        logger.info("4. If tests pass, copy generated/ to your Layer 2 project folder")
        logger.info("")

        Path("logs/engineering_crew_complete.marker").write_text(
            "COMPLETE - review generated/ before proceeding"
        )

    except KeyboardInterrupt:
        logger.info("Crew interrupted by user")
    except Exception as e:
        logger.error(f"Crew failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
