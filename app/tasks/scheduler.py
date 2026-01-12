import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import get_settings
from app.tasks.fetch_feeds import fetch_all_feeds
from app.tasks.fetch_markets import fetch_all_markets

logger = logging.getLogger(__name__)
settings = get_settings()


def create_scheduler() -> AsyncIOScheduler:
    """Create and configure the task scheduler."""
    scheduler = AsyncIOScheduler(
        job_defaults={
            'misfire_grace_time': 60 * 5  # 5 minutes grace period
        }
    )

    # Fetch RSS feeds every N minutes
    scheduler.add_job(
        fetch_all_feeds,
        trigger=IntervalTrigger(minutes=settings.fetch_interval_minutes),
        id="fetch_feeds",
        name="Fetch RSS Feeds",
        replace_existing=True,
    )

    # Fetch Polymarket data every N minutes
    scheduler.add_job(
        fetch_all_markets,
        trigger=IntervalTrigger(minutes=settings.fetch_interval_minutes),
        id="fetch_markets",
        name="Fetch Polymarket Markets",
        replace_existing=True,
    )

    logger.info(f"Scheduler configured with {settings.fetch_interval_minutes} minute interval")
    return scheduler


async def run_initial_fetch():
    """Run initial data fetch on startup."""
    logger.info("Running initial data fetch...")

    try:
        await fetch_all_feeds()
        logger.info("Initial feed fetch complete")
    except Exception as e:
        logger.error(f"Error in initial feed fetch: {e}")

    try:
        await fetch_all_markets()
        logger.info("Initial market fetch complete")
    except Exception as e:
        logger.error(f"Error in initial market fetch: {e}")
