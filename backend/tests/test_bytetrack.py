"""Tests for ByteTrack tracker: two-stage association, high/low confidence
split, track creation, lost track recovery, and cleanup.
"""

import numpy as np
import pytest

from app.detection.yolo_detector import Detection
from app.tracking.bytetrack import ByteTrackConfig, ByteTracker
from app.tracking.track import Track, TrackState


@pytest.fixture(autouse=True)
def reset_track_ids():
    Track.reset_id_counter()
    yield
    Track.reset_id_counter()


@pytest.fixture
def bt() -> ByteTracker:
    config = ByteTrackConfig(
        track_thresh=0.5,
        match_thresh=0.8,
        second_match_thresh=0.5,
        low_thresh=0.1,
        max_age=10,
        n_init=2,
        min_box_area=10.0,
    )
    return ByteTracker(config=config)


# ---------------------------------------------------------------------------
# Initialisation and reset
# ---------------------------------------------------------------------------

class TestByteTrackInit:
    def test_starts_empty(self, bt):
        assert len(bt.tracks) == 0
        assert bt._frame_count == 0

    def test_reset_clears_everything(self, bt):
        dets = [Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")]
        bt.update(dets)
        assert len(bt.tracks) > 0
        bt.reset()
        assert len(bt.tracks) == 0
        assert bt._frame_count == 0
        assert len(bt._removed_tracks) == 0


# ---------------------------------------------------------------------------
# Two-stage association
# ---------------------------------------------------------------------------

class TestTwoStageAssociation:
    def test_high_confidence_creates_tracks(self, bt):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person"),
            Detection(bbox=(300, 300, 400, 400), confidence=0.8, class_id=2, class_name="car"),
        ]
        active = bt.update(dets)
        assert len(active) == 2

    def test_low_confidence_alone_does_not_create_tracks(self, bt):
        """Low-confidence detections should only match existing tracks, not create new ones."""
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.3, class_id=0, class_name="person"),
        ]
        active = bt.update(dets)
        assert len(active) == 0

    def test_low_confidence_recovers_existing_track(self, bt):
        """An existing track should be matchable by low-confidence detections in stage 2."""
        high_det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        bt.update([high_det])
        bt.update([high_det])  # confirm
        track_id = bt.active_tracks[0].track_id

        # Now send a low-confidence detection at the same position
        low_det = Detection(bbox=(102, 102, 202, 202), confidence=0.3, class_id=0, class_name="person")
        active = bt.update([low_det])

        matched_ids = {t.track_id for t in active}
        assert track_id in matched_ids

    def test_very_low_confidence_below_low_thresh_ignored(self, bt):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.05, class_id=0, class_name="person"),
        ]
        active = bt.update(dets)
        assert len(active) == 0

    def test_tiny_box_filtered_by_min_area(self, bt):
        dets = [
            Detection(bbox=(100, 100, 102, 102), confidence=0.9, class_id=0, class_name="person"),
        ]
        active = bt.update(dets)
        assert len(active) == 0


# ---------------------------------------------------------------------------
# Track lifecycle
# ---------------------------------------------------------------------------

class TestByteTrackLifecycle:
    def test_tentative_to_confirmed(self, bt):
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        bt.update([det])
        assert bt.active_tracks[0].state == TrackState.TENTATIVE

        bt.update([det])
        confirmed = bt.confirmed_tracks
        assert len(confirmed) >= 1

    def test_unmatched_track_eventually_deleted(self, bt):
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        bt.update([det])

        for _ in range(bt._config.max_age + 50):
            bt.update([])

        assert len(bt.active_tracks) == 0

    def test_removed_tracks_list_bounded(self, bt):
        """Ensure removed tracks list does not grow unbounded."""
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        for i in range(200):
            # Create tracks then let them die
            offset = i * 50
            d = Detection(
                bbox=(offset % 600, 100, (offset % 600) + 50, 200),
                confidence=0.9,
                class_id=0,
                class_name="person",
            )
            bt.update([d])
            for _ in range(bt._config.max_age + 50):
                bt.update([])

        assert len(bt._removed_tracks) <= 1000


# ---------------------------------------------------------------------------
# IoU matrix and linear assignment
# ---------------------------------------------------------------------------

class TestByteTrackMatching:
    def test_iou_identical_boxes(self):
        iou = ByteTracker._iou((0, 0, 100, 100), (0, 0, 100, 100))
        assert iou == pytest.approx(1.0)

    def test_iou_no_overlap(self):
        iou = ByteTracker._iou((0, 0, 50, 50), (100, 100, 200, 200))
        assert iou == pytest.approx(0.0)

    def test_iou_partial(self):
        iou = ByteTracker._iou((0, 0, 100, 100), (50, 50, 150, 150))
        expected = 2500.0 / 17500.0
        assert iou == pytest.approx(expected)

    def test_linear_assignment_empty(self):
        matches, unmatched_r, unmatched_c = ByteTracker._linear_assignment(
            np.array([]).reshape(0, 0), 0.5
        )
        assert matches == []

    def test_linear_assignment_all_above_threshold(self):
        cost = np.ones((2, 2)) * 0.9
        matches, unmatched_r, unmatched_c = ByteTracker._linear_assignment(cost, 0.5)
        assert len(matches) == 0
        assert len(unmatched_r) == 2
        assert len(unmatched_c) == 2


# ---------------------------------------------------------------------------
# Multi-object consistency
# ---------------------------------------------------------------------------

class TestByteTrackMultiObject:
    def test_three_objects_tracked(self, bt):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person"),
            Detection(bbox=(300, 100, 400, 200), confidence=0.8, class_id=2, class_name="car"),
            Detection(bbox=(500, 100, 600, 200), confidence=0.7, class_id=0, class_name="person"),
        ]
        for _ in range(3):
            bt.update(dets)
        assert len(bt.active_tracks) >= 3

    def test_track_class_labels_correct(self, bt):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person"),
            Detection(bbox=(300, 300, 400, 400), confidence=0.8, class_id=2, class_name="car"),
        ]
        for _ in range(3):
            bt.update(dets)
        classes = {t.class_name for t in bt.active_tracks}
        assert "person" in classes
        assert "car" in classes
