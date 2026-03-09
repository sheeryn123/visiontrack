"""Shared pytest fixtures for VisionTrack backend tests.

Provides test database sessions, authenticated HTTP clients, sample frames,
detection objects, and tracking data used across the test suite.
"""

import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator, Generator
from unittest.mock import MagicMock

import numpy as np
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import StaticPool, create_engine, event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.detection.yolo_detector import Detection, DetectorConfig, YOLODetector
from app.main import app
from app.models.user import User
from app.tracking.track import Track, TrackState

# ---------------------------------------------------------------------------
# Async event loop
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Create a session-scoped event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# In-memory SQLite database for testing
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def db_engine():
    """Create an async engine bound to an in-memory SQLite database."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional database session that rolls back after each test."""
    session_factory = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# FastAPI test client with DB override
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP client wired to the test database."""
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Sample user and auth helpers
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def sample_user(db_session: AsyncSession) -> User:
    """Insert and return a sample user for testing."""
    user = User(
        email="test@visiontrack.local",
        username="testuser",
        hashed_password=hash_password("TestPass123!"),
        full_name="Test User",
        is_active=True,
        is_superuser=False,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def auth_token(sample_user: User) -> str:
    """Return a valid JWT access token for the sample user."""
    return create_access_token(subject=sample_user.id)


@pytest_asyncio.fixture
async def auth_client(
    client: AsyncClient, auth_token: str
) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client pre-configured with Authorization header."""
    client.headers["Authorization"] = f"Bearer {auth_token}"
    yield client


# ---------------------------------------------------------------------------
# Sample image frames
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_frame() -> np.ndarray:
    """Return a synthetic 480x640 BGR frame with random noise."""
    rng = np.random.RandomState(42)
    return rng.randint(0, 255, (480, 640, 3), dtype=np.uint8)


@pytest.fixture
def black_frame() -> np.ndarray:
    """Return a solid-black 480x640 BGR frame."""
    return np.zeros((480, 640, 3), dtype=np.uint8)


@pytest.fixture
def small_frame() -> np.ndarray:
    """Return a small 120x160 BGR frame for fast tests."""
    rng = np.random.RandomState(7)
    return rng.randint(0, 255, (120, 160, 3), dtype=np.uint8)


# ---------------------------------------------------------------------------
# Sample detections
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_detections() -> list:
    """Return a list of synthetic Detection objects."""
    return [
        Detection(bbox=(100.0, 50.0, 200.0, 250.0), confidence=0.92, class_id=0, class_name="person"),
        Detection(bbox=(300.0, 100.0, 450.0, 300.0), confidence=0.87, class_id=2, class_name="car"),
        Detection(bbox=(50.0, 200.0, 120.0, 380.0), confidence=0.75, class_id=0, class_name="person"),
        Detection(bbox=(400.0, 50.0, 550.0, 200.0), confidence=0.65, class_id=7, class_name="truck"),
        Detection(bbox=(150.0, 150.0, 250.0, 350.0), confidence=0.55, class_id=1, class_name="bicycle"),
    ]


@pytest.fixture
def overlapping_detections() -> list:
    """Return detections with high IoU overlap for NMS testing."""
    return [
        Detection(bbox=(100.0, 100.0, 200.0, 200.0), confidence=0.95, class_id=0, class_name="person"),
        Detection(bbox=(105.0, 105.0, 205.0, 205.0), confidence=0.80, class_id=0, class_name="person"),
        Detection(bbox=(102.0, 102.0, 202.0, 202.0), confidence=0.70, class_id=0, class_name="person"),
        Detection(bbox=(400.0, 400.0, 500.0, 500.0), confidence=0.90, class_id=2, class_name="car"),
    ]


# ---------------------------------------------------------------------------
# Sample tracks
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_tracks() -> list:
    """Return a list of confirmed Track objects with synthetic state."""
    Track.reset_id_counter()
    tracks = []
    for i in range(5):
        mean = np.array([
            100.0 + i * 80, 150.0 + i * 30,  # cx, cy
            0.5, 100.0,                         # aspect ratio, height
            2.0 + i, 1.0,                       # vx, vy
            0.0, 0.0,                            # va, vh
        ])
        cov = np.eye(8) * 10.0
        track = Track(
            mean=mean,
            covariance=cov,
            class_name="person" if i % 2 == 0 else "car",
            confidence=0.9 - i * 0.05,
            n_init=1,
            max_age=30,
        )
        track.state = TrackState.CONFIRMED
        tracks.append(track)
    return tracks
