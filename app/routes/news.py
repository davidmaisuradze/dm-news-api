from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Article, Source

router = APIRouter(prefix="/news")


class ArticleResponse(BaseModel):
    """Response model for article."""
    id: int
    title: str
    summary: Optional[str]
    url: str
    category: str
    source_name: Optional[str] = None
    published_at: Optional[datetime]
    fetched_at: datetime
    sentiment_score: Optional[float] = None
    keywords: Optional[dict] = None

    class Config:
        from_attributes = True


class ArticleListResponse(BaseModel):
    """Response model for article list."""
    articles: list[ArticleResponse]
    total: int
    limit: int
    offset: int


@router.get("", response_model=ArticleListResponse)
async def list_articles(
    category: Optional[str] = Query(None, description="Filter by category: politics, crypto, sports"),
    source_id: Optional[int] = Query(None, description="Filter by source ID"),
    limit: int = Query(50, ge=1, le=200, description="Number of articles to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: AsyncSession = Depends(get_db),
):
    """
    List articles with optional filtering.

    - **category**: Filter by news category (politics, crypto, sports)
    - **source_id**: Filter by specific source
    - **limit**: Number of results (max 200)
    - **offset**: Pagination offset
    """
    query = select(Article).order_by(desc(Article.published_at))

    if category:
        query = query.where(Article.category == category)
    if source_id:
        query = query.where(Article.source_id == source_id)

    # Get total count
    count_query = select(Article)
    if category:
        count_query = count_query.where(Article.category == category)
    if source_id:
        count_query = count_query.where(Article.source_id == source_id)

    result = await db.execute(count_query)
    total = len(result.all())

    # Get paginated results
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    articles = result.scalars().all()

    return ArticleListResponse(
        articles=[ArticleResponse.model_validate(a) for a in articles],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/search")
async def search_articles(
    q: str = Query(..., min_length=2, description="Search query"),
    category: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """
    Search articles by title and summary.

    Uses basic text matching. For semantic search, use the /search/semantic endpoint.
    """
    query = select(Article).where(
        Article.title.ilike(f"%{q}%") | Article.summary.ilike(f"%{q}%")
    ).order_by(desc(Article.published_at))

    if category:
        query = query.where(Article.category == category)

    query = query.limit(limit)
    result = await db.execute(query)
    articles = result.scalars().all()

    return {
        "query": q,
        "count": len(articles),
        "articles": [ArticleResponse.model_validate(a) for a in articles],
    }


@router.get("/{article_id}", response_model=ArticleResponse)
async def get_article(
    article_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific article by ID."""
    result = await db.execute(select(Article).where(Article.id == article_id))
    article = result.scalar_one_or_none()

    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    return ArticleResponse.model_validate(article)


@router.get("/{article_id}/markets")
async def get_article_markets(
    article_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get markets related to an article."""
    result = await db.execute(select(Article).where(Article.id == article_id))
    article = result.scalar_one_or_none()

    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    # Get related markets through article_market_links
    from app.models import ArticleMarketLink, Market

    query = (
        select(Market, ArticleMarketLink.relevance_score)
        .join(ArticleMarketLink)
        .where(ArticleMarketLink.article_id == article_id)
        .order_by(desc(ArticleMarketLink.relevance_score))
    )

    result = await db.execute(query)
    markets = result.all()

    return {
        "article_id": article_id,
        "markets": [
            {
                "id": m.Market.id,
                "slug": m.Market.slug,
                "question": m.Market.question,
                "category": m.Market.category,
                "relevance_score": m.relevance_score,
            }
            for m in markets
        ],
    }
