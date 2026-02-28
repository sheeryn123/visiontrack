"""Speed estimation from track displacement using pixel-to-world mapping.

Computes object speed by measuring how far a tracked bounding box centre
moves between frames, converting pixel displacement to real-world distance
using a configurable pixels-per-metre calibration factor.
"""

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.tracking.track import Track

logger = logging.getLogger(__name__)


@dataclass
class SpeedConfig:
    """Configuration for speed estimation."""
    pixels_per_meter: float = 50.0
    fps: float = 30.0
    smoothing_window: int = 5  # frames to average over
    min_displacement_pixels: float = 2.0  # ignore micro-movements
    max_speed_kmh: float = 200.0  # cap to reject outliers
    enable_perspective_correction: bool = False
    # Perspective correction: map from image regions to scale factors
    # Each entry: (y_start_norm, y_end_norm, scale_factor)
    perspective_zones: List[Tuple[float, float, float]] = field(default_factory=list)


@dataclass
class SpeedRecord:
    """Speed measurement for a single track."""
    track_id: int
    class_name: str
    speed_mps: float  # metres per second
    speed_kmh: float
    speed_mph: float
    displacement_pixels: float
    time_interval: float  # seconds
    smoothed_speed_kmh: float
    timestamp: float


class SpeedEstimator:
    """Estimates object speed from track position history.

    Uses displacement between consecutive position samples and the
    configured pixels-per-metre calibration to compute real-world speed.
    Applies temporal smoothing to reduce noise.
    """

    def __init__(self, config: Optional[SpeedConfig] = None):
        self._config = config or SpeedConfig()
        # Rolling speed history per track_id for smoothing
        self._speed_history: Dict[int, List[float]] = defaultdict(list)
        self._latest: Dict[int, SpeedRecord] = {}

    @property
    def latest_speeds(self) -> Dict[int, SpeedRecord]:
        return dict(self._latest)

    def update(self, tracks: List[Track]) -> Dict[int, SpeedRecord]:
        """Compute speed estimates for all active tracks.

        Uses the track's internal position history to compute
        displacement over the last few samples.
        """
        results: Dict[int, SpeedRecord] = {}

        for track in tracks:
            if not track.is_confirmed():
                continue

            history = track.position_history
            if len(history) < 2:
                continue

            # Use the last N samples for smoothed displacement
            n = min(len(history), self._config.smoothing_window + 1)
            recent = history[-n:]

            # Compute total displacement and time interval
            total_disp = 0.0
            for i in range(1, len(recent)):
                dx = recent[i][0] - recent[i - 1][0]
                dy = recent[i][1] - recent[i - 1][1]
                total_disp += np.sqrt(dx * dx + dy * dy)

            time_interval = recent[-1][2] - recent[0][2]
            if time_interval <= 0:
                continue

            # Average displacement per second
            disp_per_second = total_disp / time_interval

            if total_disp < self._config.min_displacement_pixels:
                # Object is essentially stationary
                speed_mps = 0.0
            else:
                # Apply perspective correction if enabled
                scale = self._get_perspective_scale(recent[-1][1])

                # Convert pixels/second to metres/second
                effective_ppm = self._config.pixels_per_meter * scale
                speed_mps = disp_per_second / max(effective_ppm, 1e-6)

            speed_kmh = speed_mps * 3.6
            speed_mph = speed_mps * 2.237

            # Cap unrealistic speeds
            if speed_kmh > self._config.max_speed_kmh:
                speed_kmh = self._config.max_speed_kmh
                speed_mps = speed_kmh / 3.6
                speed_mph = speed_mps * 2.237

            # Temporal smoothing
            self._speed_history[track.track_id].append(speed_kmh)
            if len(self._speed_history[track.track_id]) > self._config.smoothing_window * 3:
                self._speed_history[track.track_id] = (
                    self._speed_history[track.track_id][-self._config.smoothing_window * 2:]
                )

            window = self._speed_history[track.track_id][-self._config.smoothing_window:]
            smoothed = sum(window) / len(window)

            record = SpeedRecord(
                track_id=track.track_id,
                class_name=track.class_name,
                speed_mps=speed_mps,
                speed_kmh=speed_kmh,
                speed_mph=speed_mph,
                displacement_pixels=total_disp,
                time_interval=time_interval,
                smoothed_speed_kmh=smoothed,
                timestamp=time.time(),
            )

            results[track.track_id] = record
            self._latest[track.track_id] = record

        # Clean up old entries for tracks no longer active
        active_ids = {t.track_id for t in tracks}
        stale = [tid for tid in self._speed_history if tid not in active_ids]
        for tid in stale:
            del self._speed_history[tid]
            self._latest.pop(tid, None)

        return results

    def _get_perspective_scale(self, y_position: float) -> float:
        """Get the perspective correction scale factor for a given Y position.

        Objects farther from the camera (smaller Y in typical setups)
        appear to move slower in pixel space, so they need a larger scale.
        """
        if not self._config.enable_perspective_correction:
            return 1.0

        if not self._config.perspective_zones:
            return 1.0

        for y_start, y_end, scale_factor in self._config.perspective_zones:
            if y_start <= y_position <= y_end:
                return scale_factor

        # Default: linear interpolation based on Y position
        # Objects at top of frame (y=0) are farther away -> scale > 1
        # Objects at bottom (y=1) are closer -> scale ~= 1
        return 1.0 + (1.0 - y_position) * 0.5

    def get_speed(self, track_id: int) -> Optional[SpeedRecord]:
        return self._latest.get(track_id)

    def get_average_speed(self, track_id: int) -> float:
        """Return the average speed across all recorded samples for a track."""
        history = self._speed_history.get(track_id, [])
        if not history:
            return 0.0
        return sum(history) / len(history)

    def get_max_speed(self, track_id: int) -> float:
        """Return the maximum recorded speed for a track."""
        history = self._speed_history.get(track_id, [])
        return max(history) if history else 0.0

    def reset(self) -> None:
        self._speed_history.clear()
        self._latest.clear()
