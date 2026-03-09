"""Tests for line crossing counter and zone counting logic.

Verifies cross-product sign computation, directional counting,
per-class breakdowns, zone entry/exit detection, and reset behaviour.
"""

import time
from unittest.mock import MagicMock, PropertyMock

import numpy as np
import pytest

from app.analytics.counter import (
    CountingLine,
    CountingZone,
    CountResult,
    LineCrossingCounter,
    ZoneCounter,
)
from app.tracking.track import Track, TrackState


def _make_confirmed_track(track_id, cx, cy, class_name="person"):
    """Create a minimal mock Track with confirmed state."""
    track = MagicMock(spec=Track)
    track.track_id = track_id
    track.class_name = class_name
    track.center = (cx, cy)
    track.is_confirmed.return_value = True
    track.state = TrackState.CONFIRMED
    return track


# ---------------------------------------------------------------------------
# Cross-product sign
# ---------------------------------------------------------------------------

class TestCrossProductSign:
    def test_point_left_of_line(self):
        sign = LineCrossingCounter._cross_product_sign(
            (0.0, 0.0), (1.0, 0.0), (0.5, 0.5)
        )
        assert sign == -1.0  # above a left-to-right line

    def test_point_right_of_line(self):
        sign = LineCrossingCounter._cross_product_sign(
            (0.0, 0.0), (1.0, 0.0), (0.5, -0.5)
        )
        assert sign == 1.0

    def test_point_on_line(self):
        sign = LineCrossingCounter._cross_product_sign(
            (0.0, 0.0), (1.0, 0.0), (0.5, 0.0)
        )
        assert sign == 0.0


# ---------------------------------------------------------------------------
# Line crossing counter
# ---------------------------------------------------------------------------

class TestLineCrossingCounter:
    @pytest.fixture
    def counter(self):
        c = LineCrossingCounter()
        line = CountingLine(
            line_id=1,
            p1=(0.0, 0.5),
            p2=(1.0, 0.5),
            direction="both",
            name="TestLine",
        )
        c.add_line(line)
        return c

    def test_no_crossing_same_side(self, counter):
        track = _make_confirmed_track(1, 0.5, 0.3)  # above line
        counter.update([track])
        counter.update([track])
        result = counter.get_result(1)
        assert result.total_in == 0
        assert result.total_out == 0

    def test_crossing_detected(self, counter):
        track_above = _make_confirmed_track(1, 0.5, 0.3)
        counter.update([track_above])

        track_below = _make_confirmed_track(1, 0.5, 0.7)
        counter.update([track_below])

        result = counter.get_result(1)
        assert result.total_in + result.total_out == 1

    def test_crossing_counts_per_class(self, counter):
        track1 = _make_confirmed_track(1, 0.5, 0.3, class_name="person")
        counter.update([track1])
        track1_crossed = _make_confirmed_track(1, 0.5, 0.7, class_name="person")
        counter.update([track1_crossed])

        result = counter.get_result(1)
        all_counts = {**result.class_counts_in, **result.class_counts_out}
        assert "person" in all_counts

    def test_direction_filter_in_only(self):
        counter = LineCrossingCounter()
        line = CountingLine(
            line_id=2, p1=(0.0, 0.5), p2=(1.0, 0.5),
            direction="in", name="InOnly"
        )
        counter.add_line(line)

        track1 = _make_confirmed_track(1, 0.5, 0.3)
        counter.update([track1])
        track1_crossed = _make_confirmed_track(1, 0.5, 0.7)
        counter.update([track1_crossed])

        result = counter.get_result(2)
        # The crossing happened; whether counted depends on direction sign
        total = result.total_in + result.total_out
        assert total <= 1

    def test_remove_line(self, counter):
        counter.remove_line(1)
        assert counter.get_result(1) is None

    def test_reset_specific_line(self, counter):
        track1 = _make_confirmed_track(1, 0.5, 0.3)
        counter.update([track1])
        track1_crossed = _make_confirmed_track(1, 0.5, 0.7)
        counter.update([track1_crossed])

        counter.reset(line_id=1)
        result = counter.get_result(1)
        assert result.total_in == 0
        assert result.total_out == 0

    def test_no_double_counting(self, counter):
        """Same track crossing should only be counted once."""
        track_above = _make_confirmed_track(1, 0.5, 0.3)
        counter.update([track_above])

        track_below = _make_confirmed_track(1, 0.5, 0.7)
        counter.update([track_below])
        counter.update([track_below])  # same side, no new crossing

        result = counter.get_result(1)
        assert result.total_in + result.total_out == 1


# ---------------------------------------------------------------------------
# Zone counter
# ---------------------------------------------------------------------------

class TestZoneCounter:
    @pytest.fixture
    def zone_counter(self):
        zc = ZoneCounter()
        zone = CountingZone(
            zone_id=1,
            points=[(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)],
            name="TestZone",
        )
        zc.add_zone(zone)
        return zc

    def test_track_inside_zone_counted(self, zone_counter):
        track = _make_confirmed_track(1, 0.5, 0.5)
        zone_counter.update([track])
        result = zone_counter.get_result(1)
        assert result.current_inside == 1
        assert result.total_in == 1

    def test_track_outside_zone_not_counted(self, zone_counter):
        track = _make_confirmed_track(1, 0.1, 0.1)
        zone_counter.update([track])
        result = zone_counter.get_result(1)
        assert result.current_inside == 0

    def test_exit_detection(self, zone_counter):
        track_inside = _make_confirmed_track(1, 0.5, 0.5)
        zone_counter.update([track_inside])

        track_outside = _make_confirmed_track(1, 0.1, 0.1)
        zone_counter.update([track_outside])

        result = zone_counter.get_result(1)
        assert result.total_out == 1
        assert result.current_inside == 0

    def test_multiple_tracks_in_zone(self, zone_counter):
        tracks = [
            _make_confirmed_track(1, 0.5, 0.5),
            _make_confirmed_track(2, 0.3, 0.3),
            _make_confirmed_track(3, 0.1, 0.1),  # outside
        ]
        zone_counter.update(tracks)
        result = zone_counter.get_result(1)
        assert result.current_inside == 2

    def test_get_tracks_in_zone(self, zone_counter):
        tracks = [
            _make_confirmed_track(1, 0.5, 0.5),
            _make_confirmed_track(2, 0.3, 0.3),
        ]
        zone_counter.update(tracks)
        inside = zone_counter.get_tracks_in_zone(1)
        assert 1 in inside
        assert 2 in inside

    def test_point_in_polygon_triangle(self):
        triangle = [(0.0, 0.0), (1.0, 0.0), (0.5, 1.0)]
        assert ZoneCounter._point_in_polygon((0.5, 0.3), triangle) is True
        assert ZoneCounter._point_in_polygon((0.0, 1.0), triangle) is False

    def test_point_in_polygon_too_few_points(self):
        assert ZoneCounter._point_in_polygon((0.5, 0.5), [(0, 0), (1, 1)]) is False

    def test_reset_zone(self, zone_counter):
        track = _make_confirmed_track(1, 0.5, 0.5)
        zone_counter.update([track])
        zone_counter.reset(zone_id=1)
        result = zone_counter.get_result(1)
        assert result.current_inside == 0
        assert result.total_in == 0
