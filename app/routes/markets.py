from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Market, MarketPrice, ArticleMarketLink, Article

router = APIRouter(prefix="/markets")


class MarketResponse(BaseModel):
    """Response model for market."""
    id: str
    slug: str
    question: str
    description: Optional[str] = None
    category: str
    current_probability: Optional[float] = None
    volume: Optional[float] = None
    liquidity: Optional[float] = None
    end_date: Optional[datetime] = None
    is_active: bool
    last_updated: datetime

    class Config:
        from_attributes = True


class MarketListResponse(BaseModel):
    """Response model for market list."""
    markets: list[MarketResponse]
    total: int
    limit: int
    offset: int


@router.get("", response_model=MarketListResponse)
async def list_markets(
    category: Optional[str] = Query(None, description="Filter by category"),
    active: bool = Query(True, description="Only show active markets"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    List Polymarket markets.

    - **category**: Filter by category (politics, crypto, sports)
    - **active**: Only show active (non-closed) markets
    """
    query = select(Market).order_by(desc(Market.volume))

    if category:
        query = query.where(Market.category == category)
    if active:
        query = query.where(Market.is_active == True)

    # Get total count
    count_query = select(Market)
    if category:
        count_query = count_query.where(Market.category == category)
    if active:
        count_query = count_query.where(Market.is_active == True)

    result = await db.execute(count_query)
    total = len(result.all())

    # Get paginated results
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    markets = result.scalars().all()

    return MarketListResponse(
        markets=[MarketResponse.model_validate(m) for m in markets],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{market_id}", response_model=MarketResponse)
async def get_market(
    market_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific market by ID."""
    result = await db.execute(select(Market).where(Market.id == market_id))
    market = result.scalar_one_or_none()

    if not market:
        raise HTTPException(status_code=404, detail="Market not found")

    return MarketResponse.model_validate(market)


@router.get("/{market_id}/news")
async def get_market_news(
    market_id: str,
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Get news articles related to a market."""
    # Check market exists
    result = await db.execute(select(Market).where(Market.id == market_id))
    market = result.scalar_one_or_none()

    if not market:
        raise HTTPException(status_code=404, detail="Market not found")

    # Get related articles
    query = (
        select(Article, ArticleMarketLink.relevance_score)
        .join(ArticleMarketLink)
        .where(ArticleMarketLink.market_id == market_id)
        .order_by(desc(ArticleMarketLink.relevance_score))
        .limit(limit)
    )

    result = await db.execute(query)
    articles = result.all()

    return {
        "market_id": market_id,
        "market_question": market.question,
        "articles": [
            {
                "id": a.Article.id,
                "title": a.Article.title,
                "summary": a.Article.summary,
                "url": a.Article.url,
                "published_at": a.Article.published_at,
                "relevance_score": a.relevance_score,
            }
            for a in articles
        ],
    }


@router.get("/{market_id}/price-history")
async def get_market_price_history(
    market_id: str,
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """Get price history for a market."""
    result = await db.execute(select(Market).where(Market.id == market_id))
    market = result.scalar_one_or_none()

    if not market:
        raise HTTPException(status_code=404, detail="Market not found")

    query = (
        select(MarketPrice)
        .where(MarketPrice.market_id == market_id)
        .order_by(desc(MarketPrice.timestamp))
        .limit(limit)
    )

    result = await db.execute(query)
    prices = result.scalars().all()

    return {
        "market_id": market_id,
        "prices": [
            {
                "probability": p.probability,
                "volume": float(p.volume) if p.volume else None,
                "timestamp": p.timestamp,
            }
            for p in prices
        ],
    }
