from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Source

router = APIRouter(prefix="/sources")


class SourceResponse(BaseModel):
    """Response model for source."""
    id: int
    name: str
    url: str
    source_type: str
    category: str
    is_active: bool
    fetch_interval_minutes: int
    last_fetched_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SourceCreate(BaseModel):
    """Request model for creating a source."""
    name: str
    url: str
    source_type: str = "rss"
    category: str
    fetch_interval_minutes: int = 15
    extract_full_text: bool = False


@router.get("", response_model=list[SourceResponse])
async def list_sources(
    category: Optional[str] = Query(None, description="Filter by category"),
    active: bool = Query(True, description="Only show active sources"),
    db: AsyncSession = Depends(get_db),
):
    """List all configured news sources."""
    query = select(Source)

    if category:
        query = query.where(Source.category == category)
    if active:
        query = query.where(Source.is_active == True)

    result = await db.execute(query)
    sources = result.scalars().all()

    return [SourceResponse.model_validate(s) for s in sources]


@router.post("", response_model=SourceResponse)
async def create_source(
    source: SourceCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add a new news source."""
    new_source = Source(
        name=source.name,
        url=source.url,
        source_type=source.source_type,
        category=source.category,
        fetch_interval_minutes=source.fetch_interval_minutes,
        extract_full_text=source.extract_full_text,
    )

    db.add(new_source)
    await db.commit()
    await db.refresh(new_source)

    return SourceResponse.model_validate(new_source)


@router.get("/{source_id}", response_model=SourceResponse)
async def get_source(
    source_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a specific source by ID."""
    result = await db.execute(select(Source).where(Source.id == source_id))
    source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    return SourceResponse.model_validate(source)


@router.patch("/{source_id}")
async def update_source(
    source_id: int,
    is_active: Optional[bool] = None,
    fetch_interval_minutes: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
):
    """Update a source's settings."""
    result = await db.execute(select(Source).where(Source.id == source_id))
    source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    if is_active is not None:
        source.is_active = is_active
    if fetch_interval_minutes is not None:
        source.fetch_interval_minutes = fetch_interval_minutes

    await db.commit()
    await db.refresh(source)

    return SourceResponse.model_validate(source)


@router.delete("/{source_id}")
async def delete_source(
    source_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a source."""
    result = await db.execute(select(Source).where(Source.id == source_id))
    source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    await db.delete(source)
    await db.commit()

    return {"message": "Source deleted", "id": source_id}
