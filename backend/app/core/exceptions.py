"""Custom exception classes and FastAPI exception handlers."""

from typing import Any, Dict, Optional

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class VisionTrackException(Exception):
    """Base exception for all VisionTrack domain errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR", details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class EntityNotFoundError(VisionTrackException):
    """Raised when a requested entity does not exist."""

    def __init__(self, entity_type: str, entity_id: Any):
        super().__init__(
            message=f"{entity_type} with id {entity_id} not found",
            code="NOT_FOUND",
            details={"entity_type": entity_type, "entity_id": entity_id},
        )


class DuplicateEntityError(VisionTrackException):
    """Raised when creating an entity that already exists."""

    def __init__(self, entity_type: str, field: str, value: Any):
        super().__init__(
            message=f"{entity_type} with {field}={value!r} already exists",
            code="DUPLICATE",
            details={"entity_type": entity_type, "field": field, "value": value},
        )


class PipelineError(VisionTrackException):
    """Raised when a video processing pipeline operation fails."""

    def __init__(self, message: str, camera_id: Optional[int] = None):
        super().__init__(
            message=message,
            code="PIPELINE_ERROR",
            details={"camera_id": camera_id},
        )


class DetectionError(VisionTrackException):
    """Raised when the object detection model fails."""

    def __init__(self, message: str):
        super().__init__(message=message, code="DETECTION_ERROR")


class TrackingError(VisionTrackException):
    """Raised when the tracking algorithm encounters an issue."""

    def __init__(self, message: str):
        super().__init__(message=message, code="TRACKING_ERROR")


class CameraConnectionError(VisionTrackException):
    """Raised when a camera source cannot be opened or reconnected."""

    def __init__(self, source_url: str, reason: str = ""):
        super().__init__(
            message=f"Cannot connect to camera source: {source_url}. {reason}",
            code="CAMERA_CONNECTION_ERROR",
            details={"source_url": source_url, "reason": reason},
        )


# ---------------------------------------------------------------------------
# FastAPI exception handlers
# ---------------------------------------------------------------------------


async def visiontrack_exception_handler(request: Request, exc: VisionTrackException) -> JSONResponse:
    """Handle all VisionTrackException subclasses uniformly."""
    status_map = {
        "NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "DUPLICATE": status.HTTP_409_CONFLICT,
        "PIPELINE_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "DETECTION_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "TRACKING_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "CAMERA_CONNECTION_ERROR": status.HTTP_502_BAD_GATEWAY,
    }
    http_status = status_map.get(exc.code, status.HTTP_500_INTERNAL_SERVER_ERROR)
    return JSONResponse(
        status_code=http_status,
        content={
            "error": exc.code,
            "message": exc.message,
            "details": exc.details,
        },
    )


def register_exception_handlers(app):
    """Attach all custom exception handlers to the FastAPI app."""
    app.add_exception_handler(VisionTrackException, visiontrack_exception_handler)
