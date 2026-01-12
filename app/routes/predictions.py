from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Market, Article, ArticleMarketLink
from app.config import get_settings

router = APIRouter(prefix="/predictions")
settings = get_settings()


class PredictionRequest(BaseModel):
    """Request model for generating a prediction."""
    market_id: str
    include_reasoning: bool = True


class PredictionResponse(BaseModel):
    """Response model for prediction."""
    market_id: str
    market_question: str
    current_probability: Optional[float]
    predicted_direction: str  # "up", "down", "stable"
    confidence: float  # 0-1
    reasoning: Optional[str] = None
    news_summary: Optional[str] = None
    related_articles_count: int
    generated_at: datetime


@router.post("/generate", response_model=PredictionResponse)
async def generate_prediction(
    request: PredictionRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Generate an AI prediction for a market.

    Uses RAG (Retrieval-Augmented Generation) to:
    1. Fetch market details
    2. Find related news articles
    3. Generate prediction with reasoning
    """
    # Get market
    result = await db.execute(select(Market).where(Market.id == request.market_id))
    market = result.scalar_one_or_none()

    if not market:
        raise HTTPException(status_code=404, detail="Market not found")

    # Get related articles
    query = (
        select(Article, ArticleMarketLink.relevance_score)
        .join(ArticleMarketLink)
        .where(ArticleMarketLink.market_id == request.market_id)
        .order_by(desc(ArticleMarketLink.relevance_score))
        .limit(10)
    )

    result = await db.execute(query)
    related_articles = result.all()

    # Build context for LLM
    news_context = "\n".join([
        f"- {a.Article.title} ({a.Article.published_at}): {a.Article.summary or ''}"
        for a in related_articles
    ])

    # Generate prediction using OpenAI
    prediction = await _generate_llm_prediction(
        market=market,
        news_context=news_context,
        include_reasoning=request.include_reasoning,
    )

    return PredictionResponse(
        market_id=market.id,
        market_question=market.question,
        current_probability=market.current_probability,
        predicted_direction=prediction["direction"],
        confidence=prediction["confidence"],
        reasoning=prediction.get("reasoning"),
        news_summary=prediction.get("news_summary"),
        related_articles_count=len(related_articles),
        generated_at=datetime.utcnow(),
    )


async def _generate_llm_prediction(
    market: Market,
    news_context: str,
    include_reasoning: bool = True,
) -> dict:
    """
    Generate prediction using OpenAI GPT.

    This is a simplified implementation - in production you'd want:
    - Better prompt engineering
    - Structured output parsing
    - Error handling
    - Caching
    """
    import openai

    if not settings.openai_api_key:
        # Return mock prediction if no API key
        return {
            "direction": "stable",
            "confidence": 0.5,
            "reasoning": "API key not configured. This is a placeholder prediction.",
            "news_summary": news_context[:500] if news_context else None,
        }

    client = openai.AsyncOpenAI(api_key=settings.openai_api_key)

    prompt = f"""You are an expert prediction market analyst. Based on the following market and recent news, predict the likely direction of this market's probability.

Market Question: {market.question}
Current Probability: {market.current_probability or 'Unknown'}
Category: {market.category}

Recent Related News:
{news_context if news_context else 'No recent news available.'}

Provide your analysis in the following format:
1. Direction: UP, DOWN, or STABLE
2. Confidence: A number between 0 and 1
3. Brief reasoning (2-3 sentences)
4. News summary (1-2 sentences summarizing the relevant news)

Be objective and base your prediction on the news sentiment and market context."""

    try:
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert prediction market analyst."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=500,
            temperature=0.3,
        )

        # Parse response (simplified - in production use structured output)
        content = response.choices[0].message.content

        # Extract direction
        direction = "stable"
        if "UP" in content.upper():
            direction = "up"
        elif "DOWN" in content.upper():
            direction = "down"

        # Extract confidence (look for a number between 0 and 1)
        import re
        confidence_match = re.search(r"confidence[:\s]+([0-9.]+)", content.lower())
        confidence = float(confidence_match.group(1)) if confidence_match else 0.5
        confidence = max(0.0, min(1.0, confidence))

        return {
            "direction": direction,
            "confidence": confidence,
            "reasoning": content if include_reasoning else None,
            "news_summary": news_context[:500] if news_context else None,
        }

    except Exception as e:
        return {
            "direction": "stable",
            "confidence": 0.5,
            "reasoning": f"Error generating prediction: {str(e)}",
            "news_summary": None,
        }


@router.get("/market/{market_id}")
async def get_market_prediction_context(
    market_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get context for a market prediction without generating one.

    Useful for debugging or building custom predictions.
    """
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
        .limit(20)
    )

    result = await db.execute(query)
    related_articles = result.all()

    return {
        "market": {
            "id": market.id,
            "question": market.question,
            "category": market.category,
            "current_probability": market.current_probability,
            "volume": float(market.volume) if market.volume else None,
        },
        "related_articles": [
            {
                "id": a.Article.id,
                "title": a.Article.title,
                "summary": a.Article.summary,
                "published_at": a.Article.published_at,
                "relevance_score": a.relevance_score,
                "sentiment_score": a.Article.sentiment_score,
            }
            for a in related_articles
        ],
    }
