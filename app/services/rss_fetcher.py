import hashlib
import logging
from datetime import datetime
from typing import Optional

import feedparser
import httpx
from dateutil import parser as date_parser
from trafilatura import extract

from app.models import Source, Article

logger = logging.getLogger(__name__)


class RSSFetcher:
    """Service for fetching and parsing RSS feeds."""

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout, follow_redirects=True)

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def fetch_feed(self, source: Source) -> list[dict]:
        """
        Fetch and parse RSS feed from a source.

        Returns list of article dictionaries ready for database insertion.
        """
        try:
            response = await self.client.get(source.url)
            response.raise_for_status()
            feed = feedparser.parse(response.text)

            articles = []
            for entry in feed.entries:
                article = await self._parse_entry(entry, source)
                if article:
                    articles.append(article)

            logger.info(f"Fetched {len(articles)} articles from {source.name}")
            return articles

        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching {source.name}: {e}")
            return []
        except Exception as e:
            logger.error(f"Error fetching {source.name}: {e}")
            return []

    async def _parse_entry(self, entry: dict, source: Source) -> Optional[dict]:
        """Parse a single RSS entry into an article dictionary."""
        try:
            # Get external ID (use guid or link hash)
            external_id = entry.get("id") or entry.get("guid") or self._hash_url(entry.link)

            # Parse publication date
            published_at = self._parse_date(entry.get("published") or entry.get("updated"))

            # Get summary
            summary = self._clean_html(entry.get("summary", ""))

            article_data = {
                "source_id": source.id,
                "external_id": external_id,
                "title": entry.get("title", "").strip(),
                "summary": summary,
                "url": entry.link,
                "published_at": published_at,
                "category": source.category,
            }

            # Optionally extract full text
            if source.extract_full_text:
                content = await self._extract_full_text(entry.link)
                article_data["content"] = content

            return article_data

        except Exception as e:
            logger.warning(f"Error parsing entry: {e}")
            return None

    async def _extract_full_text(self, url: str) -> Optional[str]:
        """Extract full article text using Trafilatura."""
        try:
            response = await self.client.get(url)
            response.raise_for_status()
            text = extract(response.text, include_comments=False)
            return text
        except Exception as e:
            logger.warning(f"Error extracting text from {url}: {e}")
            return None

    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse date string to datetime."""
        if not date_str:
            return None
        try:
            return date_parser.parse(date_str)
        except (ValueError, TypeError):
            return None

    def _clean_html(self, html: str) -> str:
        """Remove HTML tags from summary."""
        import re
        clean = re.sub(r"<[^>]+>", "", html)
        return clean.strip()

    def _hash_url(self, url: str) -> str:
        """Create a hash of the URL for use as external_id."""
        return hashlib.sha256(url.encode()).hexdigest()[:32]


# Default RSS sources configuration
DEFAULT_SOURCES = [
    # Politics
    {"name": "BBC Politics", "url": "https://feeds.bbci.co.uk/news/politics/rss.xml", "category": "politics", "source_type": "rss"},
    {"name": "NPR Politics", "url": "https://feeds.npr.org/1014/rss.xml", "category": "politics", "source_type": "rss"},
    {"name": "The Hill", "url": "https://thehill.com/feed/?feed=partnerfeed-news-feed&format=rss", "category": "politics", "source_type": "rss"},
    {"name": "Politico", "url": "https://rss.politico.com/politics-news.xml", "category": "politics", "source_type": "rss"},

    # Crypto
    {"name": "Cointelegraph", "url": "https://cointelegraph.com/rss", "category": "crypto", "source_type": "rss"},
    {"name": "CoinDesk", "url": "https://www.coindesk.com/arc/outboundfeeds/rss", "category": "crypto", "source_type": "rss"},
    {"name": "Bitcoin.com", "url": "https://news.bitcoin.com/feed/", "category": "crypto", "source_type": "rss"},
    {"name": "Decrypt", "url": "https://decrypt.co/feed", "category": "crypto", "source_type": "rss"},

    # Sports
    {"name": "ESPN", "url": "https://www.espn.com/espn/rss/news", "category": "sports", "source_type": "rss"},
    {"name": "CBS Sports", "url": "https://www.cbssports.com/rss/headlines/", "category": "sports", "source_type": "rss"},
    {"name": "Yahoo Sports", "url": "https://sports.yahoo.com/rss/", "category": "sports", "source_type": "rss"},
]
