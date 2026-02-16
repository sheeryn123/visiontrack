"""Detection log model for storing per-frame detection results."""

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import BigInteger, DateTime, Float, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class DetectionLog(Base):
    __tablename__ = "detection_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    camera_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    frame_number: Mapped[int] = mapped_column(BigInteger, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # Detection details
    track_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    class_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    class_id: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)

    # Bounding box (normalised 0..1 coordinates)
    bbox_x1: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y1: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_x2: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y2: Mapped[float] = mapped_column(Float, nullable=False)

    # Analytics metadata
    speed_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    zone_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    # Relationships
    camera = relationship("Camera", back_populates="detections")
    zone = relationship("MonitoringZone", back_populates="detections")

    def __repr__(self) -> str:
        return (
            f"<DetectionLog id={self.id} camera={self.camera_id} "
            f"track={self.track_id} class={self.class_name} conf={self.confidence:.2f}>"
        )

    @property
    def bbox(self) -> tuple:
        """Return bounding box as (x1, y1, x2, y2) tuple."""
        return (self.bbox_x1, self.bbox_y1, self.bbox_x2, self.bbox_y2)

    @property
    def bbox_center(self) -> tuple:
        """Return centre point of the bounding box."""
        cx = (self.bbox_x1 + self.bbox_x2) / 2.0
        cy = (self.bbox_y1 + self.bbox_y2) / 2.0
        return (cx, cy)

    @property
    def bbox_area(self) -> float:
        """Return area of the bounding box (normalised)."""
        w = max(0.0, self.bbox_x2 - self.bbox_x1)
        h = max(0.0, self.bbox_y2 - self.bbox_y1)
        return w * h
