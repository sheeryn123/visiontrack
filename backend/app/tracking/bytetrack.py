"""ByteTrack: high-performance tracker using two-stage association.

ByteTrack splits detections into high-confidence and low-confidence groups,
then performs two rounds of matching:
1. Match high-confidence detections to existing tracks (IoU-based).
2. Match low-confidence detections to remaining unmatched tracks.

This approach recovers occluded objects that have low detection scores,
resulting in significantly better tracking performance.
"""

import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment

from app.detection.yolo_detector import Detection
from app.tracking.kalman_filter import KalmanFilter
from app.tracking.track import Track, TrackState

logger = logging.getLogger(__name__)


@dataclass
class ByteTrackConfig:
    """Configuration for the ByteTrack tracker."""
    track_thresh: float = 0.5       # high-confidence detection threshold
    match_thresh: float = 0.8       # IoU matching threshold for high-conf stage
    second_match_thresh: float = 0.5  # IoU matching threshold for low-conf stage
    low_thresh: float = 0.1         # minimum detection confidence to consider
    max_age: int = 30               # frames to keep lost tracks alive
    n_init: int = 3                 # hits before tentative -> confirmed
    min_box_area: float = 10.0      # minimum bounding box area in pixels


class ByteTracker:
    """Multi-object tracker using the ByteTrack algorithm.

    ByteTrack achieves high performance by not discarding low-confidence
    detections. Instead, it uses them in a second matching stage to recover
    tracks that temporarily have low detection scores (e.g., due to occlusion).
    """

    def __init__(self, config: Optional[ByteTrackConfig] = None):
        self._config = config or ByteTrackConfig()
        self._kf = KalmanFilter()
        self._tracks: List[Track] = []
        self._frame_count: int = 0
        self._removed_tracks: List[Track] = []

    @property
    def tracks(self) -> List[Track]:
        return self._tracks

    @property
    def active_tracks(self) -> List[Track]:
        return [t for t in self._tracks if not t.is_deleted()]

    @property
    def confirmed_tracks(self) -> List[Track]:
        return [t for t in self._tracks if t.is_confirmed()]

    def reset(self) -> None:
        """Clear all tracks and reset the tracker."""
        self._tracks.clear()
        self._removed_tracks.clear()
        self._frame_count = 0
        Track.reset_id_counter()

    def update(self, detections: List[Detection]) -> List[Track]:
        """Process a new frame of detections and update all tracks.

        Parameters
        ----------
        detections : list of Detection
            All detections for the current frame (all confidence levels).

        Returns
        -------
        Active (non-deleted) tracks after the update.
        """
        self._frame_count += 1

        # Separate detections into high and low confidence
        high_dets: List[Detection] = []
        low_dets: List[Detection] = []
        high_indices: List[int] = []
        low_indices: List[int] = []

        for i, det in enumerate(detections):
            if det.area < self._config.min_box_area:
                continue
            if det.confidence >= self._config.track_thresh:
                high_dets.append(det)
                high_indices.append(i)
            elif det.confidence >= self._config.low_thresh:
                low_dets.append(det)
                low_indices.append(i)

        # Split tracks: confirmed/tentative vs lost
        active_tracks = [t for t in self._tracks if t.state != TrackState.LOST]
        lost_tracks = [t for t in self._tracks if t.state == TrackState.LOST]

        # Predict all active tracks
        for track in self._tracks:
            track.predict(self._kf)

        # ---- Stage 1: Match high-confidence detections to active tracks ----
        if len(active_tracks) > 0 and len(high_dets) > 0:
            iou_matrix = self._compute_iou_matrix(active_tracks, high_dets)
            cost_matrix = 1.0 - iou_matrix

            matched_indices, unmatched_track_idx, unmatched_det_idx = (
                self._linear_assignment(cost_matrix, self._config.match_thresh)
            )
        else:
            matched_indices = []
            unmatched_track_idx = list(range(len(active_tracks)))
            unmatched_det_idx = list(range(len(high_dets)))

        # Update matched tracks
        for t_idx, d_idx in matched_indices:
            track = active_tracks[t_idx]
            det = high_dets[d_idx]
            measurement = np.array(det.to_xyah())
            track.update(self._kf, measurement, det.class_name, det.confidence)

        # ---- Stage 2: Match low-confidence detections to remaining tracks ----
        remaining_tracks = [active_tracks[i] for i in unmatched_track_idx]

        if len(remaining_tracks) > 0 and len(low_dets) > 0:
            iou_matrix_low = self._compute_iou_matrix(remaining_tracks, low_dets)
            cost_matrix_low = 1.0 - iou_matrix_low

            matched_low, unmatched_track_low, unmatched_det_low = (
                self._linear_assignment(cost_matrix_low, self._config.second_match_thresh)
            )
        else:
            matched_low = []
            unmatched_track_low = list(range(len(remaining_tracks)))
            unmatched_det_low = list(range(len(low_dets)))

        for t_idx, d_idx in matched_low:
            track = remaining_tracks[t_idx]
            det = low_dets[d_idx]
            measurement = np.array(det.to_xyah())
            track.update(self._kf, measurement, det.class_name, det.confidence)

        # Mark unmatched active tracks as missed
        still_unmatched_tracks = [remaining_tracks[i] for i in unmatched_track_low]
        for track in still_unmatched_tracks:
            track.mark_missed()

        # ---- Stage 3: Match remaining high-conf dets to lost tracks ----
        remaining_high_dets = [high_dets[i] for i in unmatched_det_idx]

        if len(lost_tracks) > 0 and len(remaining_high_dets) > 0:
            iou_matrix_lost = self._compute_iou_matrix(lost_tracks, remaining_high_dets)
            cost_matrix_lost = 1.0 - iou_matrix_lost

            matched_lost, unmatched_lost_track, unmatched_lost_det = (
                self._linear_assignment(cost_matrix_lost, self._config.match_thresh)
            )
        else:
            matched_lost = []
            unmatched_lost_track = list(range(len(lost_tracks)))
            unmatched_lost_det = list(range(len(remaining_high_dets)))

        for t_idx, d_idx in matched_lost:
            track = lost_tracks[t_idx]
            det = remaining_high_dets[d_idx]
            measurement = np.array(det.to_xyah())
            track.update(self._kf, measurement, det.class_name, det.confidence)

        # Mark unmatched lost tracks
        for i in unmatched_lost_track:
            lost_tracks[i].mark_missed()

        # ---- Stage 4: Create new tracks for unmatched high-conf detections ----
        new_dets = [remaining_high_dets[i] for i in unmatched_lost_det]
        for det in new_dets:
            measurement = np.array(det.to_xyah())
            self._create_track(measurement, det.class_name, det.confidence)

        # ---- Cleanup: remove deleted tracks ----
        removed = [t for t in self._tracks if t.is_deleted()]
        self._removed_tracks.extend(removed)
        self._tracks = [t for t in self._tracks if not t.is_deleted()]

        # Keep removed track list bounded
        if len(self._removed_tracks) > 1000:
            self._removed_tracks = self._removed_tracks[-500:]

        return self.active_tracks

    def _compute_iou_matrix(
        self, tracks: List[Track], detections: List[Detection]
    ) -> np.ndarray:
        """Compute IoU matrix between tracks and detections."""
        n_tracks = len(tracks)
        n_dets = len(detections)
        iou_matrix = np.zeros((n_tracks, n_dets), dtype=np.float64)

        for i, track in enumerate(tracks):
            track_bbox = track.bbox_xyxy
            for j, det in enumerate(detections):
                iou_matrix[i, j] = self._iou(track_bbox, det.bbox)

        return iou_matrix

    @staticmethod
    def _linear_assignment(
        cost_matrix: np.ndarray, threshold: float
    ) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
        """Solve the linear assignment problem with a cost threshold.

        Returns (matches, unmatched_rows, unmatched_cols).
        """
        if cost_matrix.size == 0:
            return (
                [],
                list(range(cost_matrix.shape[0])),
                list(range(cost_matrix.shape[1])),
            )

        row_indices, col_indices = linear_sum_assignment(cost_matrix)

        matched = []
        unmatched_rows = set(range(cost_matrix.shape[0]))
        unmatched_cols = set(range(cost_matrix.shape[1]))

        for row, col in zip(row_indices, col_indices):
            if cost_matrix[row, col] > threshold:
                continue
            matched.append((row, col))
            unmatched_rows.discard(row)
            unmatched_cols.discard(col)

        return matched, sorted(unmatched_rows), sorted(unmatched_cols)

    def _create_track(
        self,
        measurement: np.ndarray,
        class_name: str,
        confidence: float,
    ) -> Track:
        """Create and register a new track."""
        mean, covariance = self._kf.initiate(measurement)
        track = Track(
            mean=mean,
            covariance=covariance,
            class_name=class_name,
            confidence=confidence,
            n_init=self._config.n_init,
            max_age=self._config.max_age,
        )
        self._tracks.append(track)
        return track

    @staticmethod
    def _iou(
        box1: Tuple[float, float, float, float],
        box2: Tuple[float, float, float, float],
    ) -> float:
        """Compute IoU between two (x1, y1, x2, y2) bounding boxes."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])

        inter_area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        area1 = max(0.0, box1[2] - box1[0]) * max(0.0, box1[3] - box1[1])
        area2 = max(0.0, box2[2] - box2[0]) * max(0.0, box2[3] - box2[1])
        union_area = area1 + area2 - inter_area

        return inter_area / max(union_area, 1e-6)
