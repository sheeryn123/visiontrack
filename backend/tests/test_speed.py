"""Tests for speed estimation from track displacement.

Verifies pixel-to-metric conversion, smoothing, capping, perspective
correction, and stationary detection.
"""

import time
from unittest.mock import MagicMock, PropertyMock

import numpy as np
import pytest

from app.analytics.speed_estimator import SpeedConfig, SpeedEstimator, SpeedRecord
from app.tracking.track import Track, TrackState


def _make_track_with_history(track_id, positions, class_name="car"):
    """Create a mock Track with controlled position_history."""
    track = MagicMock(spec=Track)
    track.track_id = track_id
    track.class_name = class_name
    track.is_confirmed.return_value = True
    # positions: list of (cx, cy, timestamp)
    track.position_history = positions
    return track


# ---------------------------------------------------------------------------
# Basic speed estimation
# ---------------------------------------------------------------------------

class TestSpeedEstimation:
    @pytest.fixture
    def estimator(self):
        config = SpeedConfig(
            pixels_per_meter=50.0,
            fps=30.0,
            smoothing_window=3,
            min_displacement_pixels=1.0,
            max_speed_kmh=200.0,
        )
        return SpeedEstimator(config=config)

    def test_stationary_object_zero_speed(self, estimator):
        positions = [(100.0, 100.0, 1.0), (100.0, 100.0, 2.0)]
        track = _make_track_with_history(1, positions)
        results = estimator.update([track])
        assert results[1].speed_kmh == pytest.approx(0.0)

    def test_moving_object_nonzero_speed(self, estimator):
        # 50 pixels / second = 1 m/s = 3.6 km/h
        positions = [(100.0, 100.0, 0.0), (150.0, 100.0, 1.0)]
        track = _make_track_with_history(1, positions)
        results = estimator.update([track])
        record = results[1]
        assert record.speed_mps == pytest.approx(1.0, rel=0.1)
        assert record.speed_kmh == pytest.approx(3.6, rel=0.1)

    def test_speed_capped_at_max(self, estimator):
        # Very large displacement
        positions = [(0.0, 0.0, 0.0), (100000.0, 0.0, 0.001)]
        track = _make_track_with_history(1, positions)
        results = estimator.update([track])
        assert results[1].speed_kmh <= estimator._config.max_speed_kmh

    def test_single_position_no_speed(self, estimator):
        positions = [(100.0, 100.0, 1.0)]
        track = _make_track_with_history(1, positions)
        results = estimator.update([track])
        assert 1 not in results

    def test_unconfirmed_track_skipped(self, estimator):
        track = MagicMock(spec=Track)
        track.track_id = 99
        track.is_confirmed.return_value = False
        results = estimator.update([track])
        assert 99 not in results


# ---------------------------------------------------------------------------
# Smoothing and history
# ---------------------------------------------------------------------------

class TestSpeedSmoothing:
    def test_smoothed_speed_averages_window(self):
        config = SpeedConfig(
            pixels_per_meter=50.0, smoothing_window=3,
            min_displacement_pixels=0.5
        )
        estimator = SpeedEstimator(config=config)

        for i in range(5):
            displacement = 50.0 * (i + 1)  # increasing speed
            positions = [
                (0.0, 0.0, float(i)),
                (displacement, 0.0, float(i) + 1.0),
            ]
            track = _make_track_with_history(1, positions)
            estimator.update([track])

        record = estimator.get_speed(1)
        assert record is not None
        assert record.smoothed_speed_kmh > 0

    def test_get_average_speed(self):
        config = SpeedConfig(pixels_per_meter=50.0, min_displacement_pixels=0.5)
        estimator = SpeedEstimator(config=config)

        for i in range(5):
            positions = [(0.0, 0.0, float(i)), (50.0, 0.0, float(i) + 1.0)]
            track = _make_track_with_history(1, positions)
            estimator.update([track])

        avg = estimator.get_average_speed(1)
        assert avg > 0

    def test_get_max_speed(self):
        config = SpeedConfig(pixels_per_meter=50.0, min_displacement_pixels=0.5)
        estimator = SpeedEstimator(config=config)

        for i in range(3):
            positions = [(0, 0, float(i)), (50.0 * (i + 1), 0, float(i) + 1.0)]
            track = _make_track_with_history(1, positions)
            estimator.update([track])

        max_spd = estimator.get_max_speed(1)
        assert max_spd > 0


# ---------------------------------------------------------------------------
# Perspective correction
# ---------------------------------------------------------------------------

class TestPerspectiveCorrection:
    def test_no_correction_by_default(self):
        config = SpeedConfig(enable_perspective_correction=False)
        estimator = SpeedEstimator(config=config)
        scale = estimator._get_perspective_scale(0.5)
        assert scale == pytest.approx(1.0)

    def test_correction_with_zones(self):
        config = SpeedConfig(
            enable_perspective_correction=True,
            perspective_zones=[(0.0, 0.3, 2.0), (0.3, 0.7, 1.5), (0.7, 1.0, 1.0)],
        )
        estimator = SpeedEstimator(config=config)
        assert estimator._get_perspective_scale(0.1) == pytest.approx(2.0)
        assert estimator._get_perspective_scale(0.5) == pytest.approx(1.5)
        assert estimator._get_perspective_scale(0.9) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

class TestSpeedCleanup:
    def test_stale_tracks_cleaned(self):
        estimator = SpeedEstimator()
        positions = [(0, 0, 0.0), (100, 0, 1.0)]
        track = _make_track_with_history(42, positions)
        estimator.update([track])
        assert 42 in estimator.latest_speeds

        estimator.update([])  # no tracks
        assert 42 not in estimator.latest_speeds

    def test_reset_clears_all(self):
        estimator = SpeedEstimator()
        positions = [(0, 0, 0.0), (100, 0, 1.0)]
        track = _make_track_with_history(1, positions)
        estimator.update([track])
        estimator.reset()
        assert len(estimator.latest_speeds) == 0
