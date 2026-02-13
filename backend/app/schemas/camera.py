"""Camera request/response schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CameraCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    source_url: str = Field(..., min_length=1)
    source_type: str = Field(..., pattern=r"^(rtsp|file|webcam)$")
    description: Optional[str] = None
    fps_target: float = Field(default=30.0, ge=1.0, le=120.0)
    resolution_width: Optional[int] = Field(None, ge=160, le=7680)
    resolution_height: Optional[int] = Field(None, ge=120, le=4320)
    tracker_type: str = Field(default="deepsort", pattern=r"^(deepsort|bytetrack)$")
    confidence_threshold: float = Field(default=0.5, ge=0.01, le=1.0)
    iou_threshold: float = Field(default=0.45, ge=0.01, le=1.0)
    target_classes: Optional[List[str]] = None
    recording_enabled: bool = False


class CameraUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    source_url: Optional[str] = None
    source_type: Optional[str] = Field(None, pattern=r"^(rtsp|file|webcam)$")
    description: Optional[str] = None
    is_active: Optional[bool] = None
    fps_target: Optional[float] = Field(None, ge=1.0, le=120.0)
    resolution_width: Optional[int] = Field(None, ge=160, le=7680)
    resolution_height: Optional[int] = Field(None, ge=120, le=4320)
    tracker_type: Optional[str] = Field(None, pattern=r"^(deepsort|bytetrack)$")
    confidence_threshold: Optional[float] = Field(None, ge=0.01, le=1.0)
    iou_threshold: Optional[float] = Field(None, ge=0.01, le=1.0)
    target_classes: Optional[List[str]] = None
    recording_enabled: Optional[bool] = None


class CameraResponse(BaseModel):
    id: int
    name: str
    source_url: str
    source_type: str
    description: Optional[str]
    is_active: bool
    fps_target: float
    resolution_width: Optional[int]
    resolution_height: Optional[int]
    tracker_type: str
    confidence_threshold: float
    iou_threshold: float
    target_classes: Optional[List[str]]
    recording_enabled: bool
    owner_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CameraListResponse(BaseModel):
    cameras: List[CameraResponse]
    total: int
    page: int
    page_size: int
