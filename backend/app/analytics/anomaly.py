"""Anomaly detection: unusual motion, crowd density, loitering, and speed violations.

Analyses track behaviour patterns to detect anomalous events such as:
- Crowd density exceeding a threshold
- Unusual motion direction or speed
- Loitering (extended presence in a region)
- Speed violations in monitored areas
"""

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

import numpy as np

from app.tracking.track import Track

logger = logging.getLogger(__name__)


@dataclass
class AnomalyConfig:
    """Configuration for anomaly detection."""
    # Crowd density
    crowd_threshold: int = 20
    crowd_check_interval: float = 5.0  # seconds between crowd checks
    # Loitering
    loiter_radius_norm: float = 0.05  # normalised radius for "stationary"
    loiter_time_seconds: float = 120.0
    loiter_check_interval: float = 10.0
    # Speed violations
    speed_limit_kmh: float = 50.0
    speed_violation_duration: float = 3.0  # seconds above limit to trigger
    # Unusual motion
    motion_history_frames: int = 30
    direction_anomaly_threshold: float = 2.5  # stddev multiplier
    # General
    cooldown_seconds: float = 60.0  # min seconds between same anomaly type


class AnomalyType:
    CROWD_DENSITY = "crowd_density"
    LOITERING = "loitering"
    SPEED_VIOLATION = "speed_violation"
    UNUSUAL_MOTION = "unusual_motion"
    SUDDEN_APPEARANCE = "sudden_appearance"
    RAPID_DISPERSAL = "rapid_dispersal"


@dataclass
class AnomalyAlert:
    """An anomaly detection alert."""
    anomaly_type: str
    severity: str  # "info", "warning", "critical"
    description: str
    affected_tracks: List[int] = field(default_factory=list)
    zone_id: Optional[int] = None
    data: Dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class AnomalyDetector:
    """Detects anomalous behaviour patterns from tracked objects.

    Runs multiple detection strategies in parallel on each update,
    generating AnomalyAlert objects for any detected anomalies.
    """

    def __init__(self, config: Optional[AnomalyConfig] = None):
        self._config = config or AnomalyConfig()
        self._alert_callback: Optional[Callable] = None

        # State for crowd detection
        self._last_crowd_check: float = 0.0
        self._prev_track_count: int = 0

        # State for loitering detection
        self._last_loiter_check: float = 0.0
        self._track_positions: Dict[int, List[Tuple[float, float, float]]] = defaultdict(list)
        self._loitering_alerted: Set[int] = set()

        # State for speed violation detection
        self._speed_violation_start: Dict[int, float] = {}
        self._speed_alerted: Set[int] = set()

        # State for motion direction analysis
        self._direction_history: List[float] = []  # mean direction per frame
        self._motion_alerted_at: float = 0.0

        # Cooldown tracking
        self._last_alert_time: Dict[str, float] = {}

        # Historical alerts
        self._alerts: List[AnomalyAlert] = []

    def set_alert_callback(self, callback: Callable) -> None:
        """Register a callback invoked for each anomaly alert."""
        self._alert_callback = callback

    def update(
        self,
        tracks: List[Track],
        speeds: Optional[Dict[int, float]] = None,
    ) -> List[AnomalyAlert]:
        """Run all anomaly detection checks on the current frame's tracks.

        Parameters
        ----------
        tracks : list of Track
        speeds : dict mapping track_id to speed_kmh, optional

        Returns
        -------
        List of new anomaly alerts detected in this frame.
        """
        now = time.time()
        confirmed = [t for t in tracks if t.is_confirmed()]
        new_alerts: List[AnomalyAlert] = []

        # 1. Crowd density check
        crowd_alerts = self._check_crowd_density(confirmed, now)
        new_alerts.extend(crowd_alerts)

        # 2. Loitering check
        loiter_alerts = self._check_loitering(confirmed, now)
        new_alerts.extend(loiter_alerts)

        # 3. Speed violation check
        if speeds:
            speed_alerts = self._check_speed_violations(confirmed, speeds, now)
            new_alerts.extend(speed_alerts)

        # 4. Unusual motion check
        motion_alerts = self._check_unusual_motion(confirmed, now)
        new_alerts.extend(motion_alerts)

        # 5. Rapid dispersal check
        dispersal_alerts = self._check_rapid_dispersal(confirmed, now)
        new_alerts.extend(dispersal_alerts)

        # Record and notify
        for alert in new_alerts:
            self._alerts.append(alert)
            if self._alert_callback:
                self._alert_callback(alert)

        # Update previous state
        self._prev_track_count = len(confirmed)

        # Prune old alerts
        if len(self._alerts) > 5000:
            self._alerts = self._alerts[-2500:]

        return new_alerts

    def _check_crowd_density(
        self, tracks: List[Track], now: float
    ) -> List[AnomalyAlert]:
        """Detect when the number of tracked objects exceeds the threshold."""
        alerts = []

        if now - self._last_crowd_check < self._config.crowd_check_interval:
            return alerts

        self._last_crowd_check = now
        count = len(tracks)

        if count >= self._config.crowd_threshold:
            if self._can_alert(AnomalyType.CROWD_DENSITY, now):
                severity = "critical" if count >= self._config.crowd_threshold * 1.5 else "warning"
                alerts.append(AnomalyAlert(
                    anomaly_type=AnomalyType.CROWD_DENSITY,
                    severity=severity,
                    description=(
                        f"Crowd density alert: {count} objects detected "
                        f"(threshold: {self._config.crowd_threshold})"
                    ),
                    affected_tracks=[t.track_id for t in tracks],
                    data={"count": count, "threshold": self._config.crowd_threshold},
                ))
                self._last_alert_time[AnomalyType.CROWD_DENSITY] = now

        return alerts

    def _check_loitering(
        self, tracks: List[Track], now: float
    ) -> List[AnomalyAlert]:
        """Detect objects that remain stationary in a small area for too long."""
        alerts = []

        if now - self._last_loiter_check < self._config.loiter_check_interval:
            return alerts

        self._last_loiter_check = now

        for track in tracks:
            tid = track.track_id
            cx, cy = track.center
            self._track_positions[tid].append((cx, cy, now))

            # Keep only recent history
            cutoff = now - self._config.loiter_time_seconds * 1.5
            self._track_positions[tid] = [
                p for p in self._track_positions[tid] if p[2] > cutoff
            ]

            positions = self._track_positions[tid]
            if len(positions) < 5:
                continue

            # Check if track has been in a small area for loiter_time_seconds
            oldest_in_range = positions[0][2]
            duration = now - oldest_in_range

            if duration < self._config.loiter_time_seconds:
                continue

            # Compute spatial spread
            xs = [p[0] for p in positions]
            ys = [p[1] for p in positions]
            spread = np.sqrt(np.var(xs) + np.var(ys))

            if spread < self._config.loiter_radius_norm:
                if tid not in self._loitering_alerted:
                    self._loitering_alerted.add(tid)
                    alerts.append(AnomalyAlert(
                        anomaly_type=AnomalyType.LOITERING,
                        severity="warning",
                        description=(
                            f"Loitering detected: Track {tid} ({track.class_name}) "
                            f"stationary for {duration:.0f}s"
                        ),
                        affected_tracks=[tid],
                        data={
                            "duration_seconds": duration,
                            "spread": float(spread),
                            "class_name": track.class_name,
                        },
                    ))

        # Clean up tracks that are no longer active
        active_ids = {t.track_id for t in tracks}
        stale = [tid for tid in self._track_positions if tid not in active_ids]
        for tid in stale:
            del self._track_positions[tid]
            self._loitering_alerted.discard(tid)

        return alerts

    def _check_speed_violations(
        self,
        tracks: List[Track],
        speeds: Dict[int, float],
        now: float,
    ) -> List[AnomalyAlert]:
        """Detect tracks exceeding the speed limit for a sustained period."""
        alerts = []

        for track in tracks:
            tid = track.track_id
            speed = speeds.get(tid, 0.0)

            if speed > self._config.speed_limit_kmh:
                if tid not in self._speed_violation_start:
                    self._speed_violation_start[tid] = now
                elif now - self._speed_violation_start[tid] >= self._config.speed_violation_duration:
                    if tid not in self._speed_alerted:
                        self._speed_alerted.add(tid)
                        alerts.append(AnomalyAlert(
                            anomaly_type=AnomalyType.SPEED_VIOLATION,
                            severity="warning",
                            description=(
                                f"Speed violation: Track {tid} ({track.class_name}) "
                                f"at {speed:.1f} km/h (limit: {self._config.speed_limit_kmh})"
                            ),
                            affected_tracks=[tid],
                            data={
                                "speed_kmh": speed,
                                "limit_kmh": self._config.speed_limit_kmh,
                                "class_name": track.class_name,
                            },
                        ))
            else:
                self._speed_violation_start.pop(tid, None)
                self._speed_alerted.discard(tid)

        return alerts

    def _check_unusual_motion(
        self, tracks: List[Track], now: float
    ) -> List[AnomalyAlert]:
        """Detect unusual aggregate motion patterns (e.g., stampede-like)."""
        alerts = []

        if len(tracks) < 5:
            return alerts

        # Compute mean motion direction
        directions = []
        for track in tracks:
            vx, vy = track.velocity
            if abs(vx) < 0.1 and abs(vy) < 0.1:
                continue
            angle = np.arctan2(vy, vx)
            directions.append(angle)

        if len(directions) < 3:
            return alerts

        mean_dir = np.mean(directions)
        self._direction_history.append(mean_dir)

        if len(self._direction_history) > self._config.motion_history_frames:
            self._direction_history = self._direction_history[-self._config.motion_history_frames:]

        if len(self._direction_history) >= self._config.motion_history_frames:
            hist_std = np.std(self._direction_history[:-1])
            if hist_std > 0.1:
                deviation = abs(mean_dir - np.mean(self._direction_history[:-1])) / hist_std
                if deviation > self._config.direction_anomaly_threshold:
                    if self._can_alert(AnomalyType.UNUSUAL_MOTION, now):
                        alerts.append(AnomalyAlert(
                            anomaly_type=AnomalyType.UNUSUAL_MOTION,
                            severity="info",
                            description=(
                                f"Unusual motion pattern detected: direction deviation "
                                f"{deviation:.1f} sigma from normal"
                            ),
                            affected_tracks=[t.track_id for t in tracks],
                            data={"deviation_sigma": float(deviation)},
                        ))
                        self._last_alert_time[AnomalyType.UNUSUAL_MOTION] = now

        return alerts

    def _check_rapid_dispersal(
        self, tracks: List[Track], now: float
    ) -> List[AnomalyAlert]:
        """Detect sudden decrease in tracked objects (rapid dispersal)."""
        alerts = []

        current_count = len(tracks)
        if (
            self._prev_track_count >= 10
            and current_count < self._prev_track_count * 0.5
        ):
            if self._can_alert(AnomalyType.RAPID_DISPERSAL, now):
                alerts.append(AnomalyAlert(
                    anomaly_type=AnomalyType.RAPID_DISPERSAL,
                    severity="warning",
                    description=(
                        f"Rapid dispersal: object count dropped from "
                        f"{self._prev_track_count} to {current_count}"
                    ),
                    data={
                        "previous_count": self._prev_track_count,
                        "current_count": current_count,
                    },
                ))
                self._last_alert_time[AnomalyType.RAPID_DISPERSAL] = now

        return alerts

    def _can_alert(self, anomaly_type: str, now: float) -> bool:
        """Check if enough time has passed since the last alert of this type."""
        last = self._last_alert_time.get(anomaly_type, 0.0)
        return now - last >= self._config.cooldown_seconds

    @property
    def recent_alerts(self) -> List[AnomalyAlert]:
        return self._alerts[-100:]

    def reset(self) -> None:
        self._track_positions.clear()
        self._loitering_alerted.clear()
        self._speed_violation_start.clear()
        self._speed_alerted.clear()
        self._direction_history.clear()
        self._last_alert_time.clear()
        self._alerts.clear()
        self._prev_track_count = 0
