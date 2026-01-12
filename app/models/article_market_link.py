from datetime import datetime
from sqlalchemy import String, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ArticleMarketLink(Base):
    """Link between articles and related markets with relevance score."""

    __tablename__ = "article_market_links"

    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id"), primary_key=True)
    market_id: Mapped[str] = mapped_column(String(100), ForeignKey("markets.id"), primary_key=True)
    relevance_score: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    article = relationship("Article", back_populates="market_links")
    market = relationship("Market", back_populates="article_links")
