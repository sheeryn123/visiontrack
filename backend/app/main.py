"""FastAPI application entry point for VisionTrack."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import close_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle hooks."""
    logger.info("VisionTrack starting up...")
    # Ensure upload directories exist
    import os
    for directory in ["uploads", "recordings", "snapshots", "heatmaps", "models"]:
        os.makedirs(directory, exist_ok=True)
    yield
    logger.info("VisionTrack shutting down...")
    await close_db()


app = FastAPI(
    title="VisionTrack",
    description="Real-time video analytics platform with YOLOv8 detection and multi-object tracking",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for uploaded snapshots / heatmaps
app.mount("/static/snapshots", StaticFiles(directory="snapshots"), name="snapshots")
app.mount("/static/heatmaps", StaticFiles(directory="heatmaps"), name="heatmaps")

# Import and register API routers
from app.api.auth import router as auth_router  # noqa: E402
from app.api.cameras import router as cameras_router  # noqa: E402
from app.api.detections import router as detections_router  # noqa: E402
from app.api.events import router as events_router  # noqa: E402
from app.api.zones import router as zones_router  # noqa: E402
from app.api.analytics import router as analytics_router  # noqa: E402
from app.api.dashboard import router as dashboard_router  # noqa: E402
from app.api.websocket import router as ws_router  # noqa: E402

app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(cameras_router, prefix="/api/cameras", tags=["Cameras"])
app.include_router(detections_router, prefix="/api/detections", tags=["Detections"])
app.include_router(events_router, prefix="/api/events", tags=["Events"])
app.include_router(zones_router, prefix="/api/zones", tags=["Zones"])
app.include_router(analytics_router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(dashboard_router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(ws_router, prefix="/ws", tags=["WebSocket"])


@app.get("/health", tags=["Health"])
async def health_check():
    """Simple health check endpoint."""
    return {"status": "healthy", "version": "1.0.0", "service": "visiontrack"}


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "VisionTrack API",
        "docs": "/docs",
        "health": "/health",
    }
