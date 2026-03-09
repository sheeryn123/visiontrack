"""Tests for DeepSORT tracker: initialisation, matching cascade,
IoU matching, track lifecycle, and multi-frame tracking.
"""

import numpy as np
import pytest

from app.detection.yolo_detector import Detection
from app.tracking.deepsort import DeepSORTConfig, DeepSORTTracker
from app.tracking.kalman_filter import KalmanFilter
from app.tracking.track import Track, TrackState


@pytest.fixture(autouse=True)
def reset_track_ids():
    """Ensure track IDs start fresh for every test."""
    Track.reset_id_counter()
    yield
    Track.reset_id_counter()


@pytest.fixture
def tracker() -> DeepSORTTracker:
    config = DeepSORTConfig(max_age=10, n_init=2, min_confidence=0.3)
    return DeepSORTTracker(config=config)


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------

class TestDeepSORTInit:
    def test_default_config(self):
        t = DeepSORTTracker()
        assert t._config.max_age == 70
        assert t._config.n_init == 3

    def test_custom_config(self, tracker):
        assert tracker._config.max_age == 10
        assert tracker._config.n_init == 2

    def test_no_tracks_initially(self, tracker):
        assert len(tracker.tracks) == 0
        assert len(tracker.active_tracks) == 0
        assert len(tracker.confirmed_tracks) == 0

    def test_reset_clears_state(self, tracker):
        dets = [Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")]
        tracker.update(dets)
        assert len(tracker.tracks) > 0
        tracker.reset()
        assert len(tracker.tracks) == 0
        assert tracker._frame_count == 0


# ---------------------------------------------------------------------------
# Single-frame updates
# ---------------------------------------------------------------------------

class TestDeepSORTSingleFrame:
    def test_first_frame_creates_tentative_tracks(self, tracker):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person"),
            Detection(bbox=(300, 300, 400, 400), confidence=0.8, class_id=2, class_name="car"),
        ]
        active = tracker.update(dets)
        assert len(active) == 2
        for track in active:
            assert track.state == TrackState.TENTATIVE

    def test_tracks_below_min_confidence_filtered(self, tracker):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.1, class_id=0, class_name="person"),
        ]
        active = tracker.update(dets)
        assert len(active) == 0

    def test_empty_detections_no_error(self, tracker):
        active = tracker.update([])
        assert len(active) == 0


# ---------------------------------------------------------------------------
# Multi-frame tracking
# ---------------------------------------------------------------------------

class TestDeepSORTMultiFrame:
    def test_track_confirms_after_n_init_hits(self, tracker):
        """Track should transition tentative -> confirmed after n_init updates."""
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        for _ in range(tracker._config.n_init):
            tracker.update([det])

        confirmed = tracker.confirmed_tracks
        assert len(confirmed) >= 1

    def test_track_ids_are_consistent_across_frames(self, tracker):
        """Matching detection to the same track should preserve the ID."""
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        tracker.update([det])
        first_id = tracker.active_tracks[0].track_id

        # Slight movement
        det2 = Detection(bbox=(105, 105, 205, 205), confidence=0.9, class_id=0, class_name="person")
        tracker.update([det2])

        matching = [t for t in tracker.active_tracks if t.track_id == first_id]
        assert len(matching) == 1

    def test_new_detection_gets_new_track_id(self, tracker):
        det1 = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        tracker.update([det1])
        id1 = tracker.active_tracks[0].track_id

        det2 = Detection(bbox=(500, 500, 600, 600), confidence=0.9, class_id=2, class_name="car")
        tracker.update([det1, det2])

        ids = {t.track_id for t in tracker.active_tracks}
        assert id1 in ids
        assert len(ids) >= 2

    def test_lost_track_removed_after_max_age(self, tracker):
        """A track that receives no detections should eventually be deleted."""
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        tracker.update([det])
        initial_count = len(tracker.active_tracks)
        assert initial_count > 0

        # Send empty frames beyond max_age
        for _ in range(tracker._config.max_age + 40):
            tracker.update([])

        assert len(tracker.active_tracks) == 0

    def test_multiple_objects_tracked_simultaneously(self, tracker):
        dets = [
            Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person"),
            Detection(bbox=(300, 300, 400, 400), confidence=0.8, class_id=2, class_name="car"),
            Detection(bbox=(500, 100, 600, 200), confidence=0.7, class_id=0, class_name="person"),
        ]
        for _ in range(3):
            tracker.update(dets)

        assert len(tracker.active_tracks) >= 3


# ---------------------------------------------------------------------------
# Appearance features
# ---------------------------------------------------------------------------

class TestDeepSORTAppearance:
    def test_features_stored_on_track(self, tracker):
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        features = np.random.randn(1, 128).astype(np.float32)
        tracker.update([det], features=features)
        track = tracker.active_tracks[0]
        assert track.latest_feature is not None
        assert len(track.features) == 1

    def test_features_none_handled_gracefully(self, tracker):
        det = Detection(bbox=(100, 100, 200, 200), confidence=0.9, class_id=0, class_name="person")
        tracker.update([det], features=None)
        track = tracker.active_tracks[0]
        assert track.latest_feature is None


# ---------------------------------------------------------------------------
# IoU computation
# ---------------------------------------------------------------------------

class TestDeepSORTIoU:
    def test_iou_identical_boxes(self):
        iou = DeepSORTTracker._compute_iou(
            (100, 100, 200, 200), (100, 100, 200, 200)
        )
        assert iou == pytest.approx(1.0)

    def test_iou_no_overlap(self):
        iou = DeepSORTTracker._compute_iou(
            (0, 0, 50, 50), (100, 100, 200, 200)
        )
        assert iou == pytest.approx(0.0)

    def test_iou_partial_overlap(self):
        iou = DeepSORTTracker._compute_iou(
            (0, 0, 100, 100), (50, 50, 150, 150)
        )
        # Intersection: 50x50=2500, Union: 10000+10000-2500=17500
        assert iou == pytest.approx(2500.0 / 17500.0)

    def test_iou_symmetric(self):
        box1 = (10, 20, 110, 220)
        box2 = (50, 50, 150, 250)
        assert DeepSORTTracker._compute_iou(box1, box2) == pytest.approx(
            DeepSORTTracker._compute_iou(box2, box1)
        )
