"""Tests for the event system: event creation, publish/subscribe,
rate limiting, history, zone intrusion, crowd, and loitering events.
"""

import asyncio
import time
from unittest.mock import MagicMock

import pytest

from app.events.event_manager import (
    Event,
    EventManager,
    EventType,
    Severity,
)


@pytest.fixture
def em() -> EventManager:
    return EventManager(max_history=100)


# ---------------------------------------------------------------------------
# Event dataclass
# ---------------------------------------------------------------------------

class TestEvent:
    def test_event_defaults(self):
        evt = Event(event_type=EventType.OBJECT_DETECTED)
        assert evt.severity == Severity.INFO
        assert evt.camera_id is None
        assert evt.track_ids == []
        assert evt.data == {}
        assert evt.timestamp > 0

    def test_is_critical(self):
        evt = Event(event_type=EventType.ANOMALY, severity=Severity.CRITICAL)
        assert evt.is_critical is True

    def test_not_critical(self):
        evt = Event(event_type=EventType.OBJECT_DETECTED, severity=Severity.INFO)
        assert evt.is_critical is False


# ---------------------------------------------------------------------------
# Subscribe and publish
# ---------------------------------------------------------------------------

class TestSubscribePublish:
    def test_sync_handler_called(self, em):
        handler = MagicMock()
        em.subscribe(EventType.ZONE_INTRUSION, handler)
        em.set_suppression_interval(0.0)

        evt = Event(event_type=EventType.ZONE_INTRUSION, title="Test")
        em.publish(evt)
        handler.assert_called_once_with(evt)

    def test_handler_not_called_for_other_type(self, em):
        handler = MagicMock()
        em.subscribe(EventType.ZONE_INTRUSION, handler)
        em.set_suppression_interval(0.0)

        evt = Event(event_type=EventType.LOITERING, title="Other")
        em.publish(evt)
        handler.assert_not_called()

    def test_global_handler_receives_all(self, em):
        handler = MagicMock()
        em.subscribe_all(handler)
        em.set_suppression_interval(0.0)

        evt1 = Event(event_type=EventType.ZONE_INTRUSION)
        evt2 = Event(event_type=EventType.LOITERING)
        em.publish(evt1)
        em.publish(evt2)
        assert handler.call_count == 2

    def test_unsubscribe_removes_handler(self, em):
        handler = MagicMock()
        em.subscribe(EventType.ANOMALY, handler)
        em.unsubscribe(EventType.ANOMALY, handler)
        em.set_suppression_interval(0.0)

        em.publish(Event(event_type=EventType.ANOMALY))
        handler.assert_not_called()

    def test_handler_exception_does_not_crash(self, em):
        def bad_handler(evt):
            raise ValueError("Handler error")

        em.subscribe(EventType.ANOMALY, bad_handler)
        em.set_suppression_interval(0.0)

        em.publish(Event(event_type=EventType.ANOMALY))  # should not raise


# ---------------------------------------------------------------------------
# Rate limiting / suppression
# ---------------------------------------------------------------------------

class TestRateLimiting:
    def test_suppression_interval_prevents_duplicates(self, em):
        handler = MagicMock()
        em.subscribe(EventType.LOITERING, handler)
        em.set_suppression_interval(10.0)

        em.publish(Event(event_type=EventType.LOITERING))
        em.publish(Event(event_type=EventType.LOITERING))
        assert handler.call_count == 1

    def test_critical_events_bypass_suppression(self, em):
        handler = MagicMock()
        em.subscribe(EventType.CROWD_THRESHOLD, handler)
        em.set_suppression_interval(10.0)

        em.publish(Event(event_type=EventType.CROWD_THRESHOLD, severity=Severity.CRITICAL))
        em.publish(Event(event_type=EventType.CROWD_THRESHOLD, severity=Severity.CRITICAL))
        assert handler.call_count == 2

    def test_different_types_not_suppressed(self, em):
        handler = MagicMock()
        em.subscribe_all(handler)
        em.set_suppression_interval(10.0)

        em.publish(Event(event_type=EventType.ZONE_INTRUSION))
        em.publish(Event(event_type=EventType.LOITERING))
        assert handler.call_count == 2


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

class TestEventHistory:
    def test_history_stores_events(self, em):
        em.set_suppression_interval(0.0)
        for i in range(5):
            em.publish(Event(event_type=EventType.OBJECT_DETECTED, title=f"Det {i}"))
        assert len(em.history) == 5

    def test_history_bounded(self):
        em = EventManager(max_history=10)
        em.set_suppression_interval(0.0)
        for i in range(20):
            em.publish(Event(
                event_type=EventType.OBJECT_DETECTED,
                title=f"Det {i}",
                severity=Severity.CRITICAL,  # bypass suppression
            ))
        assert len(em.history) <= 10

    def test_event_counts_tracked(self, em):
        em.set_suppression_interval(0.0)
        em.publish(Event(event_type=EventType.ZONE_INTRUSION))
        em.publish(Event(event_type=EventType.ZONE_INTRUSION, severity=Severity.CRITICAL))
        counts = em.event_counts
        assert counts.get(EventType.ZONE_INTRUSION, 0) >= 1

    def test_clear_history(self, em):
        em.set_suppression_interval(0.0)
        em.publish(Event(event_type=EventType.LOITERING))
        em.clear_history()
        assert len(em.history) == 0
        assert len(em.event_counts) == 0


# ---------------------------------------------------------------------------
# Convenience event creators
# ---------------------------------------------------------------------------

class TestConvenienceCreators:
    def test_create_zone_intrusion_event(self, em):
        em.set_suppression_interval(0.0)
        handler = MagicMock()
        em.subscribe(EventType.ZONE_INTRUSION, handler)

        evt = em.create_zone_intrusion_event(
            camera_id=1, zone_id=5, zone_name="Restricted Area",
            track_ids=[10, 11], count=2,
        )
        assert evt.event_type == EventType.ZONE_INTRUSION
        assert evt.severity == Severity.WARNING
        assert evt.camera_id == 1
        assert evt.zone_id == 5
        assert "Restricted Area" in evt.title
        handler.assert_called_once()

    def test_create_crowd_event_warning(self, em):
        em.set_suppression_interval(0.0)
        evt = em.create_crowd_event(camera_id=2, count=25, threshold=20)
        assert evt.event_type == EventType.CROWD_THRESHOLD
        assert evt.severity == Severity.WARNING

    def test_create_crowd_event_critical(self, em):
        em.set_suppression_interval(0.0)
        evt = em.create_crowd_event(camera_id=2, count=35, threshold=20)
        assert evt.severity == Severity.CRITICAL

    def test_create_loitering_event(self, em):
        em.set_suppression_interval(0.0)
        evt = em.create_loitering_event(
            camera_id=3, zone_id=10, track_id=99,
            duration=180.0, class_name="person",
        )
        assert evt.event_type == EventType.LOITERING
        assert evt.track_ids == [99]
        assert "180" in evt.description


# ---------------------------------------------------------------------------
# Query / filter
# ---------------------------------------------------------------------------

class TestEventQuery:
    def test_get_recent_by_type(self, em):
        em.set_suppression_interval(0.0)
        em.publish(Event(event_type=EventType.ZONE_INTRUSION, camera_id=1))
        em.publish(Event(event_type=EventType.LOITERING, camera_id=1, severity=Severity.CRITICAL))
        em.publish(Event(event_type=EventType.ZONE_INTRUSION, camera_id=2, severity=Severity.CRITICAL))

        results = em.get_recent(event_type=EventType.ZONE_INTRUSION)
        assert all(e.event_type == EventType.ZONE_INTRUSION for e in results)

    def test_get_recent_by_camera(self, em):
        em.set_suppression_interval(0.0)
        em.publish(Event(event_type=EventType.LOITERING, camera_id=1, severity=Severity.CRITICAL))
        em.publish(Event(event_type=EventType.ANOMALY, camera_id=2))

        results = em.get_recent(camera_id=1)
        assert all(e.camera_id == 1 for e in results)

    def test_get_recent_limit(self, em):
        em.set_suppression_interval(0.0)
        for i in range(20):
            em.publish(Event(event_type=EventType.OBJECT_DETECTED, severity=Severity.CRITICAL))
        results = em.get_recent(limit=5)
        assert len(results) <= 5
