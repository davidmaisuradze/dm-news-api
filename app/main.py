import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routes import news, markets, sources, predictions
from app.tasks.scheduler import create_scheduler, run_initial_fetch

settings = get_settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Scheduler instance
scheduler = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global scheduler

    # Startup
    logger.info("Starting DM News API...")
    await init_db()

    # Create and start scheduler
    scheduler = create_scheduler()
    scheduler.start()
    logger.info("Scheduler started")

    # Run initial fetch (in background)
    import asyncio
    asyncio.create_task(run_initial_fetch())

    yield

    # Shutdown
    if scheduler:
        scheduler.shutdown()
        logger.info("Scheduler stopped")


app = FastAPI(
    title="DM News API",
    description="News scraping and aggregation API for Polymarket predictions",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(news.router, prefix=settings.api_prefix, tags=["news"])
app.include_router(markets.router, prefix=settings.api_prefix, tags=["markets"])
app.include_router(sources.router, prefix=settings.api_prefix, tags=["sources"])
app.include_router(predictions.router, prefix=settings.api_prefix, tags=["predictions"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "DM News API",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.post("/admin/fetch-now")
async def trigger_fetch():
    """Manually trigger a fetch of all feeds and markets."""
    from app.tasks.fetch_feeds import fetch_all_feeds
    from app.tasks.fetch_markets import fetch_all_markets

    feeds_count = await fetch_all_feeds()
    markets_count = await fetch_all_markets()

    return {
        "message": "Fetch complete",
        "new_articles": feeds_count,
        "markets_updated": markets_count,
    }
