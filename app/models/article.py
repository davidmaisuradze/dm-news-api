from datetime import datetime
from typing import Optional, Any
from sqlalchemy import String, Text, DateTime, Float, ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.database import Base


class Article(Base):
    """Scraped news article model."""

    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    external_id: Mapped[str] = mapped_column(String(255))  # RSS guid or URL hash
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    url: Mapped[str] = mapped_column(String(1000), unique=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    category: Mapped[str] = mapped_column(String(50))
    sentiment_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    keywords: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    embedding: Mapped[Optional[list[float]]] = mapped_column(Vector(1536), nullable=True)

    # Relationships
    source = relationship("Source", back_populates="articles")
    market_links = relationship("ArticleMarketLink", back_populates="article")

    __table_args__ = (
        Index("idx_articles_category", "category"),
        Index("idx_articles_published", "published_at"),
        Index("idx_articles_source_external", "source_id", "external_id", unique=True),
    )

    def __repr__(self) -> str:
        return f"<Article {self.title[:50]}...>"
