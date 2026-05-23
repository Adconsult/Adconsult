"""
Entry point.

Usage:
  python main.py               — start scheduler (runs daily at 09:00)
  python main.py --run-now     — run pipeline immediately and exit
"""

import argparse
import asyncio
import sys

from src.db.database import close_db, init_db
from src.logging_setup import setup_logging
from src.pipeline import Pipeline
from src.scheduler import main_loop


async def run_once():
    await init_db()
    pipeline = Pipeline()
    stats = await pipeline.run()
    await close_db()
    print("Done:", stats)


def main():
    setup_logging()

    parser = argparse.ArgumentParser(description="AdConsult Lead Generation Pipeline")
    parser.add_argument("--run-now", action="store_true", help="Run pipeline immediately and exit")
    args = parser.parse_args()

    if args.run_now:
        asyncio.run(run_once())
    else:
        asyncio.run(main_loop())


if __name__ == "__main__":
    main()
