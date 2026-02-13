"""Detection log request/response schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DetectionCreate(BaseModel):
    camera_id: int
    frame_number: int
    track_id: Optional[int] = None
    class_name: str
    class_id: int
    confidence: float = Field(..., ge=0.0, le=1.0)
    bbox_x1: float = Field(..., ge=0.0, le=1.0)
    bbox_y1: float = Field(..., ge=0.0, le=1.0)
    bbox_x2: float = Field(..., ge=0.0, le=1.0)
    bbox_y2: float = Field(..., ge=0.0, le=1.0)
    speed_estimate: Optional[float] = None
    zone_id: Optional[int] = None
    metadata_json: Optional[Dict[str, Any]] = None


class DetectionBatchCreate(BaseModel):
    """Batch insert of detections for a single frame."""
    detections: List[DetectionCreate]


class DetectionResponse(BaseModel):
    id: int
    camera_id: int
    frame_number: int
    timestamp: datetime
    track_id: Optional[int]
    class_name: str
    class_id: int
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    speed_estimate: Optional[float]
    zone_id: Optional[int]
    metadata_json: Optional[Dict[str, Any]]

    model_config = {"from_attributes": True}


class DetectionListResponse(BaseModel):
    detections: List[DetectionResponse]
    total: int
    page: int
    page_size: int


class DetectionSummary(BaseModel):
    """Aggregated detection statistics for a camera or time period."""
    camera_id: int
    total_detections: int
    unique_tracks: int
    class_distribution: Dict[str, int]
    avg_confidence: float
    time_range_start: Optional[datetime]
    time_range_end: Optional[datetime]
