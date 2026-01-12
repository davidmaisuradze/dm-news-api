import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import async_session_maker
from app.models import Market, MarketPrice
from app.services.market_fetcher import MarketFetcher

logger = logging.getLogger(__name__)


async def fetch_all_markets():
    """
    Fetch markets from Polymarket.

    This task should be run periodically (e.g., every 15 minutes).
    """
    async with async_session_maker() as db:
        fetcher = MarketFetcher()

        try:
            total_markets = 0
            offset = 0
            limit = 100

            while True:
                markets = await fetcher.fetch_markets(
                    active=True,
                    closed=False,
                    limit=limit,
                    offset=offset,
                )

                if not markets:
                    break

                for market_data in markets:
                    # Upsert market
                    await _upsert_market(db, market_data)
                    total_markets += 1

                # Store current price in history
                for market_data in markets:
                    if market_data.get("current_probability") is not None:
                        price = MarketPrice(
                            market_id=market_data["id"],
                            probability=market_data["current_probability"],
                            volume=market_data.get("volume"),
                            timestamp=datetime.utcnow(),
                        )
                        db.add(price)

                offset += limit

                # Safety limit
                if offset > 1000:
                    break

            await db.commit()
            logger.info(f"Fetched {total_markets} markets from Polymarket")

        finally:
            await fetcher.close()

        return total_markets


async def _upsert_market(db, market_data: dict):
    """Upsert a market into the database."""
    stmt = insert(Market).values(
        id=market_data["id"],
        slug=market_data["slug"],
        question=market_data["question"],
        description=market_data.get("description"),
        category=market_data["category"],
        tags=market_data.get("tags"),
        current_probability=market_data.get("current_probability"),
        volume=market_data.get("volume"),
        liquidity=market_data.get("liquidity"),
        end_date=market_data.get("end_date"),
        is_active=market_data.get("is_active", True),
        last_updated=datetime.utcnow(),
    )

    stmt = stmt.on_conflict_do_update(
        index_elements=["id"],
        set_={
            "current_probability": market_data.get("current_probability"),
            "volume": market_data.get("volume"),
            "liquidity": market_data.get("liquidity"),
            "is_active": market_data.get("is_active", True),
            "last_updated": datetime.utcnow(),
        },
    )

    await db.execute(stmt)


async def fetch_markets_by_category(category: str):
    """Fetch markets filtered by category."""
    async with async_session_maker() as db:
        fetcher = MarketFetcher()

        try:
            # Map category to tag_id (these would need to be discovered from /tags endpoint)
            tag_ids = {
                "politics": None,  # Need to discover actual tag IDs
                "crypto": None,
                "sports": None,
            }

            tag_id = tag_ids.get(category)
            markets = await fetcher.fetch_markets(
                tag_id=tag_id,
                active=True,
                limit=100,
            )

            for market_data in markets:
                await _upsert_market(db, market_data)

            await db.commit()
            return len(markets)

        finally:
            await fetcher.close()
