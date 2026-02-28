"""Zone occupancy duration tracking per track ID.

Monitors how long each tracked object stays within a defined monitoring zone,
and emits alerts when dwell time exceeds configurable thresholds.
"""

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

from app.tracking.track import Track

logger = logging.getLogger(__name__)


@dataclass
class DwellRecord:
    """Record of a track's presence within a zone."""
    track_id: int
    zone_id: int
    class_name: str
    entry_time: float
    exit_time: Optional[float] = None
    is_active: bool = True

    @property
    def duration_seconds(self) -> float:
        end = self.exit_time if self.exit_time else time.time()
        return end - self.entry_time

    @property
    def is_complete(self) -> bool:
        return self.exit_time is not None


@dataclass
class DwellZoneConfig:
    """Configuration for dwell time monitoring in a zone."""
    zone_id: int
    zone_name: str
    points: List[Tuple[float, float]]  # polygon vertices
    alert_threshold_seconds: float = 120.0  # loitering alert threshold
    warning_threshold_seconds: float = 60.0


class DwellTimeTracker:
    """Tracks how long each object dwells in configured zones.

    Maintains entry/exit records for each (track_id, zone_id) pair.
    Provides real-time dwell time queries and threshold-based alerts.
    """

    def __init__(self):
        self._zones: Dict[int, DwellZoneConfig] = {}
        # Active dwell records: (zone_id, track_id) -> DwellRecord
        self._active_records: Dict[Tuple[int, int], DwellRecord] = {}
        # Completed records for historical analysis
        self._completed_records: List[DwellRecord] = []
        # Alert callback
        self._alert_callback: Optional[Callable] = None
        # Tracks that have already triggered alerts
        self._alerted: Set[Tuple[int, int]] = set()

    def add_zone(self, config: DwellZoneConfig) -> None:
        self._zones[config.zone_id] = config

    def remove_zone(self, zone_id: int) -> None:
        self._zones.pop(zone_id, None)
        # Close active records for this zone
        to_close = [k for k in self._active_records if k[0] == zone_id]
        for key in to_close:
            record = self._active_records.pop(key)
            record.exit_time = time.time()
            record.is_active = False
            self._completed_records.append(record)

    def set_alert_callback(self, callback: Callable) -> None:
        """Register a callback invoked when dwell threshold is exceeded.

        Callback receives (zone_id, track_id, duration_seconds, record).
        """
        self._alert_callback = callback

    def update(
        self, tracks: List[Track], zone_occupancy: Dict[int, Set[int]]
    ) -> Dict[Tuple[int, int], DwellRecord]:
        """Update dwell time records based on current zone occupancy.

        Parameters
        ----------
        tracks : list of Track
        zone_occupancy : dict mapping zone_id to set of track_ids inside.

        Returns
        -------
        Currently active dwell records.
        """
        track_map = {t.track_id: t for t in tracks}
        now = time.time()

        for zone_id, zone_config in self._zones.items():
            inside_ids = zone_occupancy.get(zone_id, set())

            # Handle new entries
            for tid in inside_ids:
                key = (zone_id, tid)
                if key not in self._active_records:
                    track = track_map.get(tid)
                    class_name = track.class_name if track else "unknown"
                    self._active_records[key] = DwellRecord(
                        track_id=tid,
                        zone_id=zone_id,
                        class_name=class_name,
                        entry_time=now,
                    )
                    logger.debug("Track %d entered zone %d (%s)", tid, zone_id, zone_config.zone_name)

            # Handle exits
            active_keys = [k for k in self._active_records if k[0] == zone_id]
            for key in active_keys:
                tid = key[1]
                if tid not in inside_ids:
                    record = self._active_records.pop(key)
                    record.exit_time = now
                    record.is_active = False
                    self._completed_records.append(record)
                    self._alerted.discard(key)
                    logger.debug(
                        "Track %d exited zone %d after %.1fs",
                        tid, zone_id, record.duration_seconds,
                    )

            # Check dwell thresholds for active records
            for key in [k for k in self._active_records if k[0] == zone_id]:
                record = self._active_records[key]
                duration = record.duration_seconds

                if key not in self._alerted:
                    if duration >= zone_config.alert_threshold_seconds:
                        self._alerted.add(key)
                        logger.warning(
                            "Dwell alert: Track %d in zone %d for %.1fs (threshold: %.1fs)",
                            record.track_id, zone_id, duration,
                            zone_config.alert_threshold_seconds,
                        )
                        if self._alert_callback:
                            self._alert_callback(zone_id, record.track_id, duration, record)

        # Prune completed records to bounded size
        if len(self._completed_records) > 10000:
            self._completed_records = self._completed_records[-5000:]

        return dict(self._active_records)

    def get_active_dwell(self, zone_id: int) -> List[DwellRecord]:
        """Get all active dwell records for a zone."""
        return [
            r for k, r in self._active_records.items()
            if k[0] == zone_id
        ]

    def get_completed_dwell(
        self, zone_id: Optional[int] = None, limit: int = 100
    ) -> List[DwellRecord]:
        """Get completed dwell records, optionally filtered by zone."""
        records = self._completed_records
        if zone_id is not None:
            records = [r for r in records if r.zone_id == zone_id]
        return records[-limit:]

    def get_average_dwell(self, zone_id: int) -> float:
        """Compute average dwell time in seconds for a zone."""
        records = [r for r in self._completed_records if r.zone_id == zone_id and r.is_complete]
        if not records:
            return 0.0
        total = sum(r.duration_seconds for r in records)
        return total / len(records)

    def get_max_dwell(self, zone_id: int) -> float:
        """Return the maximum recorded dwell time for a zone."""
        records = [r for r in self._completed_records if r.zone_id == zone_id and r.is_complete]
        if not records:
            return 0.0
        return max(r.duration_seconds for r in records)

    def get_current_occupancy(self, zone_id: int) -> int:
        """Return the number of tracks currently dwelling in a zone."""
        return len([k for k in self._active_records if k[0] == zone_id])

    def reset(self) -> None:
        self._active_records.clear()
        self._completed_records.clear()
        self._alerted.clear()
