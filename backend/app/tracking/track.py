"""Track object representing a single tracked entity across frames.

Implements a state machine with states: tentative, confirmed, deleted.
Maintains a history of positions, class labels, and confidence scores.
"""

import time
from collections import deque
from enum import Enum
from typing import Deque, Dict, List, Optional, Tuple

import numpy as np


class TrackState(str, Enum):
    """Lifecycle states of a track."""
    TENTATIVE = "tentative"   # newly created, not yet confirmed
    CONFIRMED = "confirmed"   # confirmed by repeated observations
    LOST = "lost"             # missed for some frames but not yet deleted
    DELETED = "deleted"       # removed from active tracking


class Track:
    """A single tracked object.

    Attributes
    ----------
    track_id : int
        Unique identifier for this track.
    state : TrackState
        Current lifecycle state.
    class_name : str
        Most frequent class label assigned to this track.
    mean : np.ndarray
        Current Kalman filter state mean (8D).
    covariance : np.ndarray
        Current Kalman filter state covariance (8x8).
    """

    _next_id: int = 1

    def __init__(
        self,
        mean: np.ndarray,
        covariance: np.ndarray,
        class_name: str,
        confidence: float,
        n_init: int = 3,
        max_age: int = 70,
        feature: Optional[np.ndarray] = None,
        track_id: Optional[int] = None,
    ):
        if track_id is not None:
            self.track_id = track_id
        else:
            self.track_id = Track._next_id
            Track._next_id += 1

        self.mean = mean
        self.covariance = covariance
        self.state = TrackState.TENTATIVE

        self._n_init = n_init
        self._max_age = max_age

        # Observation counters
        self._hits: int = 1
        self._age: int = 1
        self._time_since_update: int = 0

        # Class voting: track the most common class label
        self._class_votes: Dict[str, int] = {class_name: 1}
        self.class_name = class_name
        self.confidence = confidence

        # Position history (for analytics: speed, dwell, trajectory)
        self._position_history: Deque[Tuple[float, float, float]] = deque(maxlen=300)
        cx, cy = float(mean[0]), float(mean[1])
        self._position_history.append((cx, cy, time.time()))

        # Appearance feature gallery for re-identification
        self._features: Deque[np.ndarray] = deque(maxlen=100)
        if feature is not None:
            self._features.append(feature)

        # Timestamps
        self.created_at: float = time.time()
        self.last_seen_at: float = time.time()

    @classmethod
    def reset_id_counter(cls):
        """Reset the global track ID counter (useful for testing)."""
        cls._next_id = 1

    # ------------------------------------------------------------------
    # State transitions
    # ------------------------------------------------------------------

    def predict(self, kf) -> None:
        """Advance the track state by one frame using Kalman prediction."""
        self.mean, self.covariance = kf.predict(self.mean, self.covariance)
        self._age += 1
        self._time_since_update += 1

    def update(
        self,
        kf,
        measurement: np.ndarray,
        class_name: str,
        confidence: float,
        feature: Optional[np.ndarray] = None,
    ) -> None:
        """Update the track with a matched detection."""
        self.mean, self.covariance = kf.update(self.mean, self.covariance, measurement)

        # Update class voting
        self._class_votes[class_name] = self._class_votes.get(class_name, 0) + 1
        self.class_name = max(self._class_votes, key=self._class_votes.get)
        self.confidence = confidence

        # Record position
        cx, cy = float(self.mean[0]), float(self.mean[1])
        self._position_history.append((cx, cy, time.time()))

        # Update appearance feature
        if feature is not None:
            self._features.append(feature)

        self._hits += 1
        self._time_since_update = 0
        self.last_seen_at = time.time()

        # State transition: tentative -> confirmed after n_init hits
        if self.state == TrackState.TENTATIVE and self._hits >= self._n_init:
            self.state = TrackState.CONFIRMED
        elif self.state == TrackState.LOST:
            self.state = TrackState.CONFIRMED

    def mark_missed(self) -> None:
        """Mark the track as missed in the current frame."""
        if self.state == TrackState.TENTATIVE:
            self.state = TrackState.DELETED
        elif self._time_since_update > self._max_age:
            if self.state == TrackState.CONFIRMED:
                self.state = TrackState.LOST
            if self._time_since_update > self._max_age + 30:
                self.state = TrackState.DELETED

    def is_confirmed(self) -> bool:
        return self.state == TrackState.CONFIRMED

    def is_deleted(self) -> bool:
        return self.state == TrackState.DELETED

    def is_tentative(self) -> bool:
        return self.state == TrackState.TENTATIVE

    # ------------------------------------------------------------------
    # Position / bbox accessors
    # ------------------------------------------------------------------

    @property
    def bbox_xyxy(self) -> Tuple[float, float, float, float]:
        """Current bounding box in (x1, y1, x2, y2) format."""
        cx, cy, a, h = self.mean[:4]
        w = a * h
        return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

    @property
    def bbox_tlwh(self) -> Tuple[float, float, float, float]:
        """Current bounding box in (top_left_x, top_left_y, width, height) format."""
        x1, y1, x2, y2 = self.bbox_xyxy
        return (x1, y1, x2 - x1, y2 - y1)

    @property
    def center(self) -> Tuple[float, float]:
        return (float(self.mean[0]), float(self.mean[1]))

    @property
    def velocity(self) -> Tuple[float, float]:
        """Current velocity (vx, vy) in pixels per frame."""
        return (float(self.mean[4]), float(self.mean[5]))

    @property
    def speed_pixels_per_frame(self) -> float:
        vx, vy = self.velocity
        return np.sqrt(vx ** 2 + vy ** 2)

    # ------------------------------------------------------------------
    # History and features
    # ------------------------------------------------------------------

    @property
    def position_history(self) -> List[Tuple[float, float, float]]:
        """List of (cx, cy, timestamp) tuples."""
        return list(self._position_history)

    @property
    def trajectory(self) -> List[Tuple[float, float]]:
        """List of (cx, cy) without timestamps."""
        return [(x, y) for x, y, _ in self._position_history]

    @property
    def features(self) -> List[np.ndarray]:
        return list(self._features)

    @property
    def latest_feature(self) -> Optional[np.ndarray]:
        return self._features[-1] if self._features else None

    @property
    def age(self) -> int:
        return self._age

    @property
    def hits(self) -> int:
        return self._hits

    @property
    def time_since_update(self) -> int:
        return self._time_since_update

    @property
    def lifetime_seconds(self) -> float:
        return time.time() - self.created_at

    def __repr__(self) -> str:
        return (
            f"<Track id={self.track_id} state={self.state.value} "
            f"class={self.class_name} hits={self._hits} age={self._age}>"
        )
