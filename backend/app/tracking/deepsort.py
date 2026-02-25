"""DeepSORT tracker: Kalman filter prediction + Hungarian matching + appearance features.

Implements the full DeepSORT pipeline:
1. Predict all existing track states forward.
2. Compute cost matrix using appearance (cosine distance) and motion (Mahalanobis).
3. Solve assignment problem with the Hungarian algorithm.
4. Update matched tracks, create new tracks, mark lost tracks.
"""

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

from app.detection.yolo_detector import Detection
from app.tracking.kalman_filter import KalmanFilter
from app.tracking.track import Track, TrackState

logger = logging.getLogger(__name__)

# Chi-squared 95th percentile thresholds for gating (4 degrees of freedom)
CHI2_THRESHOLD_95 = 9.4877


@dataclass
class DeepSORTConfig:
    """Configuration for the DeepSORT tracker."""
    max_age: int = 70
    n_init: int = 3
    max_iou_distance: float = 0.7
    max_cosine_distance: float = 0.3
    nn_budget: int = 100
    lambda_weight: float = 0.98  # weight for appearance vs motion cost
    gating_threshold: float = CHI2_THRESHOLD_95
    min_confidence: float = 0.3


class DeepSORTTracker:
    """Multi-object tracker using the DeepSORT algorithm.

    Combines a Kalman filter for motion prediction with appearance
    features (deep embeddings) for re-identification. Uses the Hungarian
    algorithm to solve the assignment problem between predicted tracks
    and new detections.
    """

    def __init__(self, config: Optional[DeepSORTConfig] = None):
        self._config = config or DeepSORTConfig()
        self._kf = KalmanFilter()
        self._tracks: List[Track] = []
        self._frame_count: int = 0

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
        self._frame_count = 0
        Track.reset_id_counter()

    def update(
        self,
        detections: List[Detection],
        features: Optional[np.ndarray] = None,
    ) -> List[Track]:
        """Process a new frame of detections and update tracks.

        Parameters
        ----------
        detections : list of Detection
            New detections for the current frame.
        features : ndarray of shape (N, D), optional
            Appearance feature vectors for each detection.

        Returns
        -------
        Active (non-deleted) tracks after the update.
        """
        self._frame_count += 1

        # Step 1: Predict all tracks forward
        for track in self._tracks:
            track.predict(self._kf)

        # Filter detections by minimum confidence
        filtered_dets = [d for d in detections if d.confidence >= self._config.min_confidence]

        # Convert detections to measurement format (cx, cy, a, h)
        measurements = np.array(
            [d.to_xyah() for d in filtered_dets], dtype=np.float64
        ).reshape(-1, 4)

        # Step 2: Split tracks into confirmed and unconfirmed
        confirmed_indices = [
            i for i, t in enumerate(self._tracks)
            if t.is_confirmed()
        ]
        unconfirmed_indices = [
            i for i, t in enumerate(self._tracks)
            if t.is_tentative()
        ]

        # Step 3: Matching cascade for confirmed tracks
        matched_tracks, matched_dets, unmatched_tracks_c, unmatched_dets = (
            self._matching_cascade(
                confirmed_indices,
                filtered_dets,
                measurements,
                features,
            )
        )

        # Step 4: IoU matching for remaining tracks (unconfirmed + unmatched confirmed)
        remaining_track_indices = list(unconfirmed_indices) + list(unmatched_tracks_c)
        remaining_det_indices = list(unmatched_dets)

        matched_t2, matched_d2, unmatched_t2, unmatched_d2 = self._iou_matching(
            remaining_track_indices,
            remaining_det_indices,
            filtered_dets,
        )

        matched_tracks.extend(matched_t2)
        matched_dets.extend(matched_d2)

        # Step 5: Update matched tracks
        for track_idx, det_idx in zip(matched_tracks, matched_dets):
            feature = features[det_idx] if features is not None else None
            self._tracks[track_idx].update(
                self._kf,
                measurements[det_idx],
                filtered_dets[det_idx].class_name,
                filtered_dets[det_idx].confidence,
                feature=feature,
            )

        # Step 6: Mark unmatched tracks as missed
        all_unmatched_tracks = set(unmatched_t2)
        for idx in confirmed_indices:
            if idx not in set(matched_tracks):
                all_unmatched_tracks.add(idx)
        for idx in unconfirmed_indices:
            if idx not in set(matched_tracks):
                all_unmatched_tracks.add(idx)

        for idx in all_unmatched_tracks:
            self._tracks[idx].mark_missed()

        # Step 7: Create new tracks for unmatched detections
        for det_idx in unmatched_d2:
            feature = features[det_idx] if features is not None else None
            self._create_track(
                measurements[det_idx],
                filtered_dets[det_idx].class_name,
                filtered_dets[det_idx].confidence,
                feature=feature,
            )

        # Step 8: Remove deleted tracks
        self._tracks = [t for t in self._tracks if not t.is_deleted()]

        return self.active_tracks

    def _matching_cascade(
        self,
        track_indices: List[int],
        detections: List[Detection],
        measurements: np.ndarray,
        features: Optional[np.ndarray],
    ) -> Tuple[List[int], List[int], List[int], List[int]]:
        """Cascade matching: prioritise tracks that were recently seen.

        Matches detections to tracks in order of increasing time_since_update,
        so frequently-observed tracks are matched first.
        """
        if len(track_indices) == 0 or len(detections) == 0:
            return [], [], list(track_indices), list(range(len(detections)))

        unmatched_detections = list(range(len(detections)))
        matched_tracks: List[int] = []
        matched_dets: List[int] = []

        # Group tracks by time_since_update (cascade levels)
        max_cascade = self._config.max_age
        for level in range(max_cascade):
            if len(unmatched_detections) == 0:
                break

            level_tracks = [
                idx for idx in track_indices
                if self._tracks[idx].time_since_update == 1 + level
                and idx not in matched_tracks
            ]
            if len(level_tracks) == 0:
                continue

            # Build cost matrix for this cascade level
            cost_matrix = self._build_cost_matrix(
                level_tracks,
                unmatched_detections,
                detections,
                measurements,
                features,
            )

            # Apply gating
            cost_matrix = self._gate_cost_matrix(
                cost_matrix,
                level_tracks,
                unmatched_detections,
                measurements,
            )

            # Solve assignment
            row_indices, col_indices = linear_sum_assignment(cost_matrix)

            new_unmatched = []
            for det_idx in unmatched_detections:
                col = unmatched_detections.index(det_idx)
                if col not in col_indices:
                    new_unmatched.append(det_idx)

            for row, col in zip(row_indices, col_indices):
                track_idx = level_tracks[row]
                det_idx = unmatched_detections[col]

                if cost_matrix[row, col] > 0.7:
                    # Cost too high, treat as unmatched
                    if det_idx not in new_unmatched:
                        new_unmatched.append(det_idx)
                    continue

                matched_tracks.append(track_idx)
                matched_dets.append(det_idx)

            unmatched_detections = new_unmatched

        unmatched_track_indices = [
            idx for idx in track_indices if idx not in matched_tracks
        ]

        return matched_tracks, matched_dets, unmatched_track_indices, unmatched_detections

    def _iou_matching(
        self,
        track_indices: List[int],
        detection_indices: List[int],
        detections: List[Detection],
    ) -> Tuple[List[int], List[int], List[int], List[int]]:
        """Match using IoU distance for unconfirmed and remaining tracks."""
        if len(track_indices) == 0 or len(detection_indices) == 0:
            return [], [], list(track_indices), list(detection_indices)

        # Build IoU cost matrix
        cost_matrix = np.zeros((len(track_indices), len(detection_indices)))
        for i, tidx in enumerate(track_indices):
            track_bbox = self._tracks[tidx].bbox_xyxy
            for j, didx in enumerate(detection_indices):
                det_bbox = detections[didx].bbox
                iou = self._compute_iou(track_bbox, det_bbox)
                cost_matrix[i, j] = 1.0 - iou

        # Apply IoU threshold gating
        cost_matrix[cost_matrix > self._config.max_iou_distance] = 1.0 + 1e-5

        row_indices, col_indices = linear_sum_assignment(cost_matrix)

        matched_tracks: List[int] = []
        matched_dets: List[int] = []
        unmatched_tracks = list(track_indices)
        unmatched_dets = list(detection_indices)

        for row, col in zip(row_indices, col_indices):
            if cost_matrix[row, col] > self._config.max_iou_distance:
                continue

            tidx = track_indices[row]
            didx = detection_indices[col]
            matched_tracks.append(tidx)
            matched_dets.append(didx)

            if tidx in unmatched_tracks:
                unmatched_tracks.remove(tidx)
            if didx in unmatched_dets:
                unmatched_dets.remove(didx)

        return matched_tracks, matched_dets, unmatched_tracks, unmatched_dets

    def _build_cost_matrix(
        self,
        track_indices: List[int],
        detection_indices: List[int],
        detections: List[Detection],
        measurements: np.ndarray,
        features: Optional[np.ndarray],
    ) -> np.ndarray:
        """Build combined appearance + motion cost matrix."""
        n_tracks = len(track_indices)
        n_dets = len(detection_indices)
        cost_matrix = np.zeros((n_tracks, n_dets))

        for i, tidx in enumerate(track_indices):
            track = self._tracks[tidx]
            for j, didx in enumerate(detection_indices):
                # Motion cost (Mahalanobis distance)
                maha_dist = self._kf.gating_distance(
                    track.mean,
                    track.covariance,
                    measurements[didx:didx + 1],
                )
                motion_cost = maha_dist[0]

                # Appearance cost (cosine distance)
                appearance_cost = 1.0  # max cost if no features
                if features is not None and track.latest_feature is not None:
                    det_feature = features[didx]
                    track_feature = track.latest_feature
                    cos_sim = np.dot(det_feature, track_feature) / (
                        np.linalg.norm(det_feature) * np.linalg.norm(track_feature) + 1e-6
                    )
                    appearance_cost = 1.0 - cos_sim

                # Weighted combination
                lam = self._config.lambda_weight
                cost_matrix[i, j] = lam * appearance_cost + (1 - lam) * min(
                    motion_cost / self._config.gating_threshold, 1.0
                )

        return cost_matrix

    def _gate_cost_matrix(
        self,
        cost_matrix: np.ndarray,
        track_indices: List[int],
        detection_indices: List[int],
        measurements: np.ndarray,
    ) -> np.ndarray:
        """Apply Mahalanobis gating to the cost matrix."""
        gated = cost_matrix.copy()
        for i, tidx in enumerate(track_indices):
            track = self._tracks[tidx]
            det_measurements = np.array(
                [measurements[didx] for didx in detection_indices]
            )
            if len(det_measurements) == 0:
                continue
            distances = self._kf.gating_distance(
                track.mean, track.covariance, det_measurements
            )
            for j, dist in enumerate(distances):
                if dist > self._config.gating_threshold:
                    gated[i, j] = 1.0 + 1e-5  # effectively infinite
        return gated

    def _create_track(
        self,
        measurement: np.ndarray,
        class_name: str,
        confidence: float,
        feature: Optional[np.ndarray] = None,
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
            feature=feature,
        )
        self._tracks.append(track)
        return track

    @staticmethod
    def _compute_iou(
        box1: Tuple[float, float, float, float],
        box2: Tuple[float, float, float, float],
    ) -> float:
        """Compute IoU between two (x1, y1, x2, y2) bounding boxes."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])

        intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        area1 = max(0.0, box1[2] - box1[0]) * max(0.0, box1[3] - box1[1])
        area2 = max(0.0, box2[2] - box2[0]) * max(0.0, box2[3] - box2[1])
        union = area1 + area2 - intersection

        return intersection / max(union, 1e-6)
