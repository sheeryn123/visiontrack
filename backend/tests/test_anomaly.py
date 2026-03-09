"""Tests for anomaly detection: crowd density, loitering, speed violations,
unusual motion, and rapid dispersal.
"""

import time
from unittest.mock import MagicMock

import numpy as np
import pytest

from app.analytics.anomaly import (
    AnomalyAlert,
    AnomalyConfig,
    AnomalyDetector,
    AnomalyType,
)
from app.tracking.track import Track, TrackState


def _mock_track(track_id, cx=0.5, cy=0.5, vx=0.0, vy=0.0, class_name="person"):
    track = MagicMock(spec=Track)
    track.track_id = track_id
    track.class_name = class_name
    track.center = (cx, cy)
    track.velocity = (vx, vy)
    track.is_confirmed.return_value = True
    return track


# ---------------------------------------------------------------------------
# Crowd density
# ---------------------------------------------------------------------------

class TestCrowdDensity:
    def test_below_threshold_no_alert(self):
        config = AnomalyConfig(crowd_threshold=10, crowd_check_interval=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        tracks = [_mock_track(i) for i in range(5)]
        alerts = detector.update(tracks)
        crowd_alerts = [a for a in alerts if a.anomaly_type == AnomalyType.CROWD_DENSITY]
        assert len(crowd_alerts) == 0

    def test_at_threshold_triggers_warning(self):
        config = AnomalyConfig(crowd_threshold=5, crowd_check_interval=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        tracks = [_mock_track(i) for i in range(6)]
        alerts = detector.update(tracks)
        crowd_alerts = [a for a in alerts if a.anomaly_type == AnomalyType.CROWD_DENSITY]
        assert len(crowd_alerts) == 1
        assert crowd_alerts[0].severity == "warning"

    def test_high_count_triggers_critical(self):
        config = AnomalyConfig(crowd_threshold=5, crowd_check_interval=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        tracks = [_mock_track(i) for i in range(8)]  # >= threshold * 1.5
        alerts = detector.update(tracks)
        crowd_alerts = [a for a in alerts if a.anomaly_type == AnomalyType.CROWD_DENSITY]
        assert len(crowd_alerts) == 1
        assert crowd_alerts[0].severity == "critical"

    def test_cooldown_prevents_duplicate(self):
        config = AnomalyConfig(crowd_threshold=3, crowd_check_interval=0.0, cooldown_seconds=999)
        detector = AnomalyDetector(config=config)
        tracks = [_mock_track(i) for i in range(5)]
        alerts1 = detector.update(tracks)
        alerts2 = detector.update(tracks)
        crowd1 = [a for a in alerts1 if a.anomaly_type == AnomalyType.CROWD_DENSITY]
        crowd2 = [a for a in alerts2 if a.anomaly_type == AnomalyType.CROWD_DENSITY]
        assert len(crowd1) == 1
        assert len(crowd2) == 0


# ---------------------------------------------------------------------------
# Loitering
# ---------------------------------------------------------------------------

class TestLoitering:
    def test_short_presence_no_alert(self):
        config = AnomalyConfig(
            loiter_time_seconds=120.0,
            loiter_check_interval=0.0,
            loiter_radius_norm=0.05,
            cooldown_seconds=0.0,
        )
        detector = AnomalyDetector(config=config)
        track = _mock_track(1, cx=0.5, cy=0.5)
        alerts = detector.update([track])
        loiter = [a for a in alerts if a.anomaly_type == AnomalyType.LOITERING]
        assert len(loiter) == 0

    def test_loitering_detected_with_history(self):
        """Simulate enough position history for loitering detection."""
        config = AnomalyConfig(
            loiter_time_seconds=1.0,  # very short for testing
            loiter_check_interval=0.0,
            loiter_radius_norm=0.1,
            cooldown_seconds=0.0,
        )
        detector = AnomalyDetector(config=config)
        track = _mock_track(1, cx=0.5, cy=0.5)

        # Force history by directly manipulating internal state
        base_time = time.time() - 5.0  # 5 seconds ago
        detector._track_positions[1] = [
            (0.50, 0.50, base_time + i * 0.5) for i in range(12)
        ]
        detector._last_loiter_check = 0.0

        alerts = detector.update([track])
        loiter = [a for a in alerts if a.anomaly_type == AnomalyType.LOITERING]
        assert len(loiter) == 1


# ---------------------------------------------------------------------------
# Speed violations
# ---------------------------------------------------------------------------

class TestSpeedViolation:
    def test_below_limit_no_alert(self):
        config = AnomalyConfig(speed_limit_kmh=50.0, speed_violation_duration=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        track = _mock_track(1)
        alerts = detector.update([track], speeds={1: 30.0})
        speed_alerts = [a for a in alerts if a.anomaly_type == AnomalyType.SPEED_VIOLATION]
        assert len(speed_alerts) == 0

    def test_above_limit_with_duration_triggers(self):
        config = AnomalyConfig(speed_limit_kmh=50.0, speed_violation_duration=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        track = _mock_track(1, class_name="car")

        # Force start time to be in the past
        detector._speed_violation_start[1] = time.time() - 10
        alerts = detector.update([track], speeds={1: 80.0})
        speed_alerts = [a for a in alerts if a.anomaly_type == AnomalyType.SPEED_VIOLATION]
        assert len(speed_alerts) == 1


# ---------------------------------------------------------------------------
# Rapid dispersal
# ---------------------------------------------------------------------------

class TestRapidDispersal:
    def test_rapid_drop_triggers_alert(self):
        config = AnomalyConfig(cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        detector._prev_track_count = 20
        tracks = [_mock_track(i) for i in range(5)]
        alerts = detector.update(tracks)
        dispersal = [a for a in alerts if a.anomaly_type == AnomalyType.RAPID_DISPERSAL]
        assert len(dispersal) == 1

    def test_gradual_drop_no_alert(self):
        config = AnomalyConfig(cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        detector._prev_track_count = 20
        tracks = [_mock_track(i) for i in range(15)]
        alerts = detector.update(tracks)
        dispersal = [a for a in alerts if a.anomaly_type == AnomalyType.RAPID_DISPERSAL]
        assert len(dispersal) == 0


# ---------------------------------------------------------------------------
# Alert callback and reset
# ---------------------------------------------------------------------------

class TestAnomalyCallbackAndReset:
    def test_alert_callback_invoked(self):
        callback = MagicMock()
        config = AnomalyConfig(crowd_threshold=2, crowd_check_interval=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        detector.set_alert_callback(callback)

        tracks = [_mock_track(i) for i in range(5)]
        detector.update(tracks)
        assert callback.called

    def test_reset_clears_state(self):
        config = AnomalyConfig(crowd_threshold=2, crowd_check_interval=0.0, cooldown_seconds=0.0)
        detector = AnomalyDetector(config=config)
        tracks = [_mock_track(i) for i in range(5)]
        detector.update(tracks)

        detector.reset()
        assert len(detector.recent_alerts) == 0
        assert detector._prev_track_count == 0
