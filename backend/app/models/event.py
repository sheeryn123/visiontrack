"""Analytics event model for storing alerts and detected events."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    camera_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    zone_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(
        String(20), server_default="'info'", nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snapshot_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    track_ids: Mapped[Optional[List]] = mapped_column(JSONB, nullable=True)
    data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    # Acknowledgement
    acknowledged: Mapped[bool] = mapped_column(
        Boolean, server_default="false", nullable=False
    )
    acknowledged_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # Relationships
    camera = relationship("Camera", back_populates="events")
    zone = relationship("MonitoringZone", back_populates="events")

    def __repr__(self) -> str:
        return (
            f"<AnalyticsEvent id={self.id} type={self.event_type!r} "
            f"severity={self.severity} camera={self.camera_id}>"
        )

    @property
    def is_critical(self) -> bool:
        return self.severity == "critical"

    @property
    def is_acknowledged(self) -> bool:
        return self.acknowledged
