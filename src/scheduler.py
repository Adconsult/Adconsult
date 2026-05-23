"""
Daily scheduler — runs the pipeline once a day at a configured time.
Can also be invoked via cron: python main.py --run-now
"""

import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.db.database import close_db, init_db
from src.pipeline import Pipeline

logger = logging.getLogger(__name__)

# Default: run every day at 09:00
RUN_HOUR = 9
RUN_MINUTE = 0


async def run_pipeline_job():
    logger.info("=== Pipeline job started ===")
    pipeline = Pipeline()
    stats = await pipeline.run()
    logger.info("=== Pipeline job finished: %s ===", stats)


def start_scheduler():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_pipeline_job,
        trigger=CronTrigger(hour=RUN_HOUR, minute=RUN_MINUTE),
        id="daily_pipeline",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.start()
    logger.info("Scheduler started — pipeline runs daily at %02d:%02d", RUN_HOUR, RUN_MINUTE)
    return scheduler


async def main_loop():
    await init_db()
    scheduler = start_scheduler()
    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        await close_db()
