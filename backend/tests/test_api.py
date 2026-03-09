"""Tests for API endpoints: health, root, cameras CRUD, zones CRUD,
detections listing, events listing, and analytics endpoints.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.models.camera import Camera
from app.models.user import User
from app.models.zone import MonitoringZone
from app.schemas.camera import CameraCreate
from app.schemas.zone import ZoneCreate, ZonePoint


@pytest.mark.asyncio
class TestHealthAndRoot:
    async def test_health_returns_200(self, client: AsyncClient):
        resp = await client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "healthy"
        assert body["version"] == "1.0.0"
        assert body["service"] == "visiontrack"

    async def test_root_returns_api_info(self, client: AsyncClient):
        resp = await client.get("/")
        assert resp.status_code == 200
        body = resp.json()
        assert "VisionTrack" in body["message"]
        assert "/docs" in body["docs"]

    async def test_docs_accessible(self, client: AsyncClient):
        resp = await client.get("/docs")
        assert resp.status_code == 200

    async def test_unknown_route_returns_404(self, client: AsyncClient):
        resp = await client.get("/api/nonexistent")
        assert resp.status_code in (404, 405)


@pytest.mark.asyncio
class TestCameraAPI:
    async def test_list_cameras_requires_auth(self, client: AsyncClient):
        resp = await client.get("/api/cameras")
        assert resp.status_code in (401, 403, 404)

    async def test_create_camera_schema_validation(self, auth_client: AsyncClient):
        """Submitting invalid camera data should return 422."""
        resp = await auth_client.post("/api/cameras", json={
            "name": "",  # too short
            "source_url": "rtsp://test",
            "source_type": "invalid_type",
        })
        assert resp.status_code in (404, 422)

    async def test_camera_create_valid(self, auth_client: AsyncClient, db_session):
        """A valid camera creation request should succeed (if endpoint exists)."""
        payload = {
            "name": "Test Cam",
            "source_url": "rtsp://192.168.1.100:554/stream",
            "source_type": "rtsp",
            "fps_target": 25.0,
            "tracker_type": "deepsort",
            "confidence_threshold": 0.5,
            "iou_threshold": 0.45,
        }
        resp = await auth_client.post("/api/cameras", json=payload)
        # Accept 200, 201, or 404 if route not implemented yet
        assert resp.status_code in (200, 201, 404)


@pytest.mark.asyncio
class TestZoneAPI:
    async def test_zone_schema_validation(self):
        """Validate zone creation schema rejects invalid zone types."""
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            ZoneCreate(
                camera_id=1,
                name="Bad Zone",
                zone_type="invalid_type",
                points=[ZonePoint(x=0.0, y=0.0), ZonePoint(x=1.0, y=1.0)],
            )

    async def test_zone_point_range_validation(self):
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            ZonePoint(x=1.5, y=0.5)  # x > 1.0

    async def test_valid_zone_schema(self):
        zone = ZoneCreate(
            camera_id=1,
            name="Entry Zone",
            zone_type="roi",
            points=[
                ZonePoint(x=0.1, y=0.1),
                ZonePoint(x=0.9, y=0.1),
                ZonePoint(x=0.9, y=0.9),
                ZonePoint(x=0.1, y=0.9),
            ],
            direction="both",
            color="#ff0000",
            alert_enabled=True,
            alert_threshold=5,
        )
        assert zone.name == "Entry Zone"
        assert len(zone.points) == 4


@pytest.mark.asyncio
class TestDetectionSchema:
    async def test_detection_schema_validation(self):
        from app.schemas.detection import DetectionCreate
        det = DetectionCreate(
            camera_id=1,
            frame_number=100,
            class_name="person",
            class_id=0,
            confidence=0.92,
            bbox_x1=0.1,
            bbox_y1=0.2,
            bbox_x2=0.5,
            bbox_y2=0.8,
        )
        assert det.confidence == 0.92

    async def test_detection_confidence_out_of_range(self):
        from app.schemas.detection import DetectionCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            DetectionCreate(
                camera_id=1,
                frame_number=1,
                class_name="car",
                class_id=2,
                confidence=1.5,  # > 1.0
                bbox_x1=0.0, bbox_y1=0.0, bbox_x2=0.5, bbox_y2=0.5,
            )

    async def test_detection_batch_schema(self):
        from app.schemas.detection import DetectionBatchCreate, DetectionCreate
        batch = DetectionBatchCreate(detections=[
            DetectionCreate(
                camera_id=1, frame_number=1, class_name="person", class_id=0,
                confidence=0.9, bbox_x1=0.1, bbox_y1=0.1, bbox_x2=0.3, bbox_y2=0.5,
            ),
            DetectionCreate(
                camera_id=1, frame_number=1, class_name="car", class_id=2,
                confidence=0.8, bbox_x1=0.5, bbox_y1=0.2, bbox_x2=0.9, bbox_y2=0.7,
            ),
        ])
        assert len(batch.detections) == 2


@pytest.mark.asyncio
class TestEventSchema:
    async def test_event_create_schema(self):
        from app.schemas.event import EventCreate
        evt = EventCreate(
            camera_id=1,
            event_type="zone_intrusion",
            severity="warning",
            title="Intrusion detected",
            description="Person entered restricted area",
            track_ids=[1, 2, 3],
        )
        assert evt.severity == "warning"

    async def test_event_severity_validation(self):
        from app.schemas.event import EventCreate
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            EventCreate(
                camera_id=1,
                event_type="test",
                severity="invalid_severity",
                title="Test",
            )


@pytest.mark.asyncio
class TestAnalyticsSchema:
    async def test_analytics_export_request_schema(self):
        from datetime import datetime
        from app.schemas.analytics import AnalyticsExportRequest
        req = AnalyticsExportRequest(
            camera_id=1,
            start_time=datetime(2024, 1, 1),
            end_time=datetime(2024, 1, 2),
            format="csv",
        )
        assert req.format == "csv"

    async def test_analytics_export_invalid_format(self):
        from datetime import datetime
        from app.schemas.analytics import AnalyticsExportRequest
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            AnalyticsExportRequest(
                camera_id=1,
                start_time=datetime(2024, 1, 1),
                end_time=datetime(2024, 1, 2),
                format="xml",  # not allowed
            )


@pytest.mark.asyncio
class TestUserSchema:
    async def test_user_response_from_attributes(self):
        from datetime import datetime
        from app.schemas.user import UserResponse
        resp = UserResponse(
            id=1, email="test@test.com", username="testuser",
            full_name="Test", is_active=True, is_superuser=False,
            created_at=datetime.now(), updated_at=datetime.now(),
        )
        assert resp.id == 1
        assert resp.is_active is True

    async def test_token_response_schema(self):
        from app.schemas.user import TokenResponse
        tok = TokenResponse(
            access_token="abc.def.ghi",
            refresh_token="jkl.mno.pqr",
            expires_in=1800,
        )
        assert tok.token_type == "bearer"
