"""Monitoring zone request/response schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ZonePoint(BaseModel):
    x: float = Field(..., ge=0.0, le=1.0, description="Normalised X coordinate")
    y: float = Field(..., ge=0.0, le=1.0, description="Normalised Y coordinate")


class ZoneCreate(BaseModel):
    camera_id: int
    name: str = Field(..., min_length=1, max_length=200)
    zone_type: str = Field(..., pattern=r"^(counting_line|roi|exclusion|tripwire)$")
    points: List[ZonePoint] = Field(..., min_length=2)
    direction: Optional[str] = Field(None, pattern=r"^(in|out|both)$")
    color: str = Field(default="#00ff00", pattern=r"^#[0-9a-fA-F]{6}$")
    alert_enabled: bool = False
    alert_threshold: Optional[int] = Field(None, ge=1)
    dwell_threshold_seconds: Optional[float] = Field(None, ge=1.0)


class ZoneUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    zone_type: Optional[str] = Field(None, pattern=r"^(counting_line|roi|exclusion|tripwire)$")
    points: Optional[List[ZonePoint]] = None
    direction: Optional[str] = Field(None, pattern=r"^(in|out|both)$")
    color: Optional[str] = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    alert_enabled: Optional[bool] = None
    alert_threshold: Optional[int] = Field(None, ge=1)
    dwell_threshold_seconds: Optional[float] = Field(None, ge=1.0)
    is_active: Optional[bool] = None


class ZoneResponse(BaseModel):
    id: int
    camera_id: int
    name: str
    zone_type: str
    points: List[Dict[str, Any]]
    direction: Optional[str]
    color: str
    alert_enabled: bool
    alert_threshold: Optional[int]
    dwell_threshold_seconds: Optional[float]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ZoneListResponse(BaseModel):
    zones: List[ZoneResponse]
    total: int
