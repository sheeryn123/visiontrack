"""Analytics request/response schemas for counting, speed, heatmap, and anomaly data."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CountingResult(BaseModel):
    zone_id: int
    zone_name: str
    total_in: int = 0
    total_out: int = 0
    current_count: int = 0
    class_counts: Dict[str, int] = {}
    timestamp: datetime


class SpeedEstimate(BaseModel):
    track_id: int
    class_name: str
    speed_kmh: float
    speed_mph: float
    displacement_pixels: float
    time_interval_seconds: float
    timestamp: datetime


class DwellTimeRecord(BaseModel):
    track_id: int
    zone_id: int
    zone_name: str
    class_name: str
    entry_time: datetime
    exit_time: Optional[datetime] = None
    duration_seconds: float


class HeatmapData(BaseModel):
    camera_id: int
    width: int
    height: int
    data: List[List[float]]  # 2D normalised intensity grid
    max_value: float
    generated_at: datetime


class AnomalyReport(BaseModel):
    camera_id: int
    anomaly_type: str  # crowd_density, unusual_motion, loitering, speed_violation
    severity: str
    description: str
    affected_tracks: List[int] = []
    zone_id: Optional[int] = None
    data: Dict[str, Any] = {}
    detected_at: datetime


class AnalyticsDashboard(BaseModel):
    """Aggregated analytics for the dashboard view."""
    camera_id: int
    period_start: datetime
    period_end: datetime
    total_detections: int
    unique_objects: int
    class_distribution: Dict[str, int]
    hourly_counts: List[Dict[str, Any]]
    zone_summaries: List[Dict[str, Any]]
    active_alerts: int
    avg_dwell_time_seconds: Optional[float]
    peak_occupancy: int
    current_occupancy: int


class TimeSeriesPoint(BaseModel):
    timestamp: datetime
    value: float
    label: Optional[str] = None


class AnalyticsTimeSeries(BaseModel):
    metric: str
    camera_id: int
    points: List[TimeSeriesPoint]
    aggregation: str = "1h"


class ObjectDistributionEntry(BaseModel):
    class_name: str
    count: int
    percentage: float


class AnalyticsExportRequest(BaseModel):
    camera_id: int
    start_time: datetime
    end_time: datetime
    include_detections: bool = True
    include_events: bool = True
    include_heatmap: bool = False
    format: str = Field(default="csv", pattern=r"^(csv|json)$")
