"""Analytics event request/response schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EventCreate(BaseModel):
    camera_id: int
    zone_id: Optional[int] = None
    event_type: str = Field(..., min_length=1, max_length=100)
    severity: str = Field(default="info", pattern=r"^(info|warning|critical)$")
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None
    snapshot_path: Optional[str] = None
    track_ids: Optional[List[int]] = None
    data: Optional[Dict[str, Any]] = None


class EventAcknowledge(BaseModel):
    acknowledged: bool = True


class EventResponse(BaseModel):
    id: int
    camera_id: int
    zone_id: Optional[int]
    event_type: str
    severity: str
    title: str
    description: Optional[str]
    snapshot_path: Optional[str]
    track_ids: Optional[List[int]]
    data: Optional[Dict[str, Any]]
    acknowledged: bool
    acknowledged_by: Optional[int]
    acknowledged_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class EventListResponse(BaseModel):
    events: List[EventResponse]
    total: int
    page: int
    page_size: int


class EventFilterParams(BaseModel):
    camera_id: Optional[int] = None
    event_type: Optional[str] = None
    severity: Optional[str] = None
    acknowledged: Optional[bool] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
