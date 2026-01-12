import logging
from datetime import datetime
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# Polymarket Gamma API base URL
GAMMA_API_BASE = "https://gamma-api.polymarket.com"


class MarketFetcher:
    """Service for fetching Polymarket market data."""

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.client = httpx.AsyncClient(
            base_url=GAMMA_API_BASE,
            timeout=timeout,
        )

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def fetch_markets(
        self,
        tag_id: Optional[int] = None,
        active: bool = True,
        closed: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        """
        Fetch markets from Polymarket Gamma API.

        Args:
            tag_id: Optional tag ID to filter by category
            active: Only return active markets
            closed: Include closed markets
            limit: Number of markets to fetch
            offset: Pagination offset
        """
        try:
            params = {
                "limit": limit,
                "offset": offset,
                "closed": str(closed).lower(),
            }
            if tag_id:
                params["tag_id"] = tag_id

            response = await self.client.get("/events", params=params)
            response.raise_for_status()
            data = response.json()

            markets = []
            for event in data:
                market = self._parse_event(event)
                if market:
                    markets.append(market)

            logger.info(f"Fetched {len(markets)} markets from Polymarket")
            return markets

        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching markets: {e}")
            return []
        except Exception as e:
            logger.error(f"Error fetching markets: {e}")
            return []

    async def fetch_tags(self, limit: int = 100) -> list[dict]:
        """Fetch available tags/categories from Polymarket."""
        try:
            response = await self.client.get("/tags", params={"limit": limit})
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error fetching tags: {e}")
            return []

    async def fetch_market_by_slug(self, slug: str) -> Optional[dict]:
        """Fetch a specific market by its slug."""
        try:
            response = await self.client.get(f"/events/slug/{slug}")
            response.raise_for_status()
            return self._parse_event(response.json())
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise
        except Exception as e:
            logger.error(f"Error fetching market {slug}: {e}")
            return None

    def _parse_event(self, event: dict) -> Optional[dict]:
        """Parse a Polymarket event into a market dictionary."""
        try:
            # Extract main market from markets array
            markets = event.get("markets", [])
            if not markets:
                return None

            primary_market = markets[0]

            # Calculate category from tags
            tags = event.get("tags", [])
            category = self._determine_category(tags)

            # Parse end date
            end_date = None
            if event.get("endDate"):
                try:
                    end_date = datetime.fromisoformat(event["endDate"].replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    pass

            return {
                "id": str(event.get("id", primary_market.get("id", ""))),
                "slug": event.get("slug", ""),
                "question": event.get("title", ""),
                "description": event.get("description", ""),
                "category": category,
                "tags": tags,
                "current_probability": self._extract_probability(primary_market),
                "volume": float(primary_market.get("volume", 0) or 0),
                "liquidity": float(primary_market.get("liquidity", 0) or 0),
                "end_date": end_date,
                "is_active": not event.get("closed", False),
            }
        except Exception as e:
            logger.warning(f"Error parsing event: {e}")
            return None

    def _determine_category(self, tags: list) -> str:
        """Determine market category from tags."""
        tag_names = [t.get("label", "").lower() for t in tags if isinstance(t, dict)]
        tag_names_str = " ".join(tag_names)

        if any(term in tag_names_str for term in ["politic", "election", "president", "congress", "vote"]):
            return "politics"
        elif any(term in tag_names_str for term in ["crypto", "bitcoin", "ethereum", "blockchain", "defi"]):
            return "crypto"
        elif any(term in tag_names_str for term in ["sport", "nfl", "nba", "mlb", "soccer", "football", "basketball"]):
            return "sports"
        else:
            return "other"

    def _extract_probability(self, market: dict) -> Optional[float]:
        """Extract current probability from market data."""
        try:
            # Try to get from outcomePrices
            prices = market.get("outcomePrices", [])
            if prices and len(prices) > 0:
                # First outcome is typically "Yes"
                return float(prices[0])
            return None
        except (ValueError, TypeError, IndexError):
            return None


# Common tag IDs for filtering
TAG_IDS = {
    "politics": 1,  # These are example IDs - need to fetch actual IDs
    "crypto": 2,
    "sports": 3,
}
