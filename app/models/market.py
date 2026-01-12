from datetime import datetime
from typing import Optional, Any
from sqlalchemy import String, Text, DateTime, Float, Numeric, Index, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.database import Base


class Market(Base):
    """Polymarket market model."""

    __tablename__ = "markets"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    slug: Mapped[str] = mapped_column(String(255))
    question: Mapped[str] = mapped_column(Text)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(100))
    tags: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    current_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    volume: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    liquidity: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    embedding: Mapped[Optional[list[float]]] = mapped_column(Vector(1536), nullable=True)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    article_links = relationship("ArticleMarketLink", back_populates="market")
    price_history = relationship("MarketPrice", back_populates="market")

    __table_args__ = (
        Index("idx_markets_category", "category"),
        Index("idx_markets_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Market {self.slug}>"


class MarketPrice(Base):
    """Market price history model."""

    __tablename__ = "market_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[str] = mapped_column(String(100), ForeignKey("markets.id"))
    probability: Mapped[float] = mapped_column(Float)
    volume: Mapped[Optional[float]] = mapped_column(Numeric, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    market = relationship("Market", back_populates="price_history")

    __table_args__ = (
        Index("idx_market_prices_market_time", "market_id", "timestamp"),
    )
