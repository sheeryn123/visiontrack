"""Monitoring zone model for defining ROIs, counting lines, and exclusion areas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MonitoringZone(Base):
    __tablename__ = "monitoring_zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    camera_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(50), nullable=False)  # counting_line, roi, exclusion, tripwire
    points: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    direction: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # in, out, both
    color: Mapped[str] = mapped_column(String(7), server_default="'#00ff00'", nullable=False)
    alert_enabled: Mapped[bool] = mapped_column(Boolean, server_default="false", nullable=False)
    alert_threshold: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    dwell_threshold_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    camera = relationship("Camera", back_populates="zones")
    detections = relationship("DetectionLog", back_populates="zone")
    events = relationship("AnalyticsEvent", back_populates="zone")

    def __repr__(self) -> str:
        return f"<MonitoringZone id={self.id} name={self.name!r} type={self.zone_type}>"

    def contains_point(self, x: float, y: float) -> bool:
        """Check if a normalised (x, y) point is inside this zone polygon.

        Uses the ray-casting algorithm for point-in-polygon testing.
        Only valid for zone_type 'roi' or 'exclusion' (polygonal zones).
        """
        if self.zone_type in ("counting_line", "tripwire"):
            return False

        polygon = self.points
        n = len(polygon)
        if n < 3:
            return False

        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = polygon[i]["x"], polygon[i]["y"]
            xj, yj = polygon[j]["x"], polygon[j]["y"]

            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
            j = i

        return inside

    def line_segment(self) -> tuple:
        """Return the line segment for counting_line / tripwire zones.

        Returns ((x1, y1), (x2, y2)) or raises ValueError.
        """
        if self.zone_type not in ("counting_line", "tripwire"):
            raise ValueError(f"Zone type {self.zone_type} does not define a line segment")
        if len(self.points) < 2:
            raise ValueError("Line zone requires at least 2 points")

        p1 = self.points[0]
        p2 = self.points[1]
        return ((p1["x"], p1["y"]), (p2["x"], p2["y"]))
