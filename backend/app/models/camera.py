"""Camera source model representing an RTSP stream, file, or webcam."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Camera(Base):
    __tablename__ = "cameras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)  # rtsp, file, webcam
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true", nullable=False)

    # Processing config
    fps_target: Mapped[float] = mapped_column(Float, server_default="30.0", nullable=False)
    resolution_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    resolution_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    tracker_type: Mapped[str] = mapped_column(String(50), server_default="'deepsort'", nullable=False)
    confidence_threshold: Mapped[float] = mapped_column(Float, server_default="0.5", nullable=False)
    iou_threshold: Mapped[float] = mapped_column(Float, server_default="0.45", nullable=False)
    target_classes: Mapped[Optional[List]] = mapped_column(JSONB, nullable=True)
    recording_enabled: Mapped[bool] = mapped_column(Boolean, server_default="false", nullable=False)

    # Ownership
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    owner = relationship("User", back_populates="cameras")
    zones = relationship("MonitoringZone", back_populates="camera", cascade="all, delete-orphan")
    detections = relationship("DetectionLog", back_populates="camera", cascade="all, delete-orphan")
    events = relationship("AnalyticsEvent", back_populates="camera", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Camera id={self.id} name={self.name!r} type={self.source_type}>"
