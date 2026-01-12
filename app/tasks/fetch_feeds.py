import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import async_session_maker
from app.models import Source, Article
from app.services.rss_fetcher import RSSFetcher, DEFAULT_SOURCES

logger = logging.getLogger(__name__)


async def fetch_all_feeds():
    """
    Fetch articles from all active RSS sources.

    This task should be run periodically (e.g., every 15 minutes).
    """
    async with async_session_maker() as db:
        # Get all active sources
        result = await db.execute(
            select(Source).where(Source.is_active == True)
        )
        sources = result.scalars().all()

        if not sources:
            logger.info("No active sources found. Initializing default sources...")
            await initialize_default_sources(db)
            result = await db.execute(select(Source).where(Source.is_active == True))
            sources = result.scalars().all()

        fetcher = RSSFetcher()
        total_new = 0

        try:
            for source in sources:
                logger.info(f"Fetching from {source.name}...")
                articles = await fetcher.fetch_feed(source)

                new_count = 0
                for article_data in articles:
                    # Use upsert to handle duplicates (check both unique constraints)
                    stmt = insert(Article).values(**article_data)
                    stmt = stmt.on_conflict_do_nothing(
                        index_elements=["source_id", "external_id"]
                    )
                    try:
                        async with db.begin_nested():
                            result = await db.execute(stmt)
                            if result.rowcount > 0:
                                new_count += 1
                    except Exception:
                        # URL conflict - article already exists with different source/external_id
                        pass

                # Update last_fetched_at
                source.last_fetched_at = datetime.utcnow()
                total_new += new_count

                logger.info(f"  -> {new_count} new articles from {source.name}")

            await db.commit()
            logger.info(f"Fetch complete. Total new articles: {total_new}")

        finally:
            await fetcher.close()

        return total_new


async def initialize_default_sources(db):
    """Initialize default RSS sources in the database."""
    for source_data in DEFAULT_SOURCES:
        source = Source(
            name=source_data["name"],
            url=source_data["url"],
            category=source_data["category"],
            source_type=source_data["source_type"],
            is_active=True,
            fetch_interval_minutes=15,
        )
        db.add(source)

    await db.commit()
    logger.info(f"Initialized {len(DEFAULT_SOURCES)} default sources")


async def fetch_single_source(source_id: int):
    """Fetch articles from a single source by ID."""
    async with async_session_maker() as db:
        result = await db.execute(select(Source).where(Source.id == source_id))
        source = result.scalar_one_or_none()

        if not source:
            logger.error(f"Source {source_id} not found")
            return 0

        fetcher = RSSFetcher()
        try:
            articles = await fetcher.fetch_feed(source)

            new_count = 0
            for article_data in articles:
                stmt = insert(Article).values(**article_data)
                stmt = stmt.on_conflict_do_nothing(
                    index_elements=["source_id", "external_id"]
                )
                try:
                    async with db.begin_nested():
                        result = await db.execute(stmt)
                        if result.rowcount > 0:
                            new_count += 1
                except Exception:
                    pass

            source.last_fetched_at = datetime.utcnow()
            await db.commit()

            return new_count
        finally:
            await fetcher.close()
