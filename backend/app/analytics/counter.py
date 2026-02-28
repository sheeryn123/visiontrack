"""Line-crossing counter and zone-based counting with direction detection.

Counts objects crossing a defined line segment or entering/exiting a polygon
zone, with per-class breakdowns and direction awareness.
"""

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import numpy as np

from app.tracking.track import Track

logger = logging.getLogger(__name__)


@dataclass
class CountingLine:
    """A line segment used for counting objects crossing it."""
    line_id: int
    p1: Tuple[float, float]  # (x, y) normalised start point
    p2: Tuple[float, float]  # (x, y) normalised end point
    direction: str = "both"  # "in", "out", "both"
    name: str = ""


@dataclass
class CountingZone:
    """A polygon zone for counting objects inside it."""
    zone_id: int
    points: List[Tuple[float, float]]
    name: str = ""


@dataclass
class CountResult:
    """Accumulated counting results for a line or zone."""
    total_in: int = 0
    total_out: int = 0
    current_inside: int = 0
    class_counts_in: Dict[str, int] = field(default_factory=dict)
    class_counts_out: Dict[str, int] = field(default_factory=dict)
    class_counts_inside: Dict[str, int] = field(default_factory=dict)
    last_updated: float = 0.0


class LineCrossingCounter:
    """Counts objects crossing defined line segments.

    Uses the cross-product method to determine which side of the line
    a track's centre point is on. A crossing is detected when the sign
    changes between consecutive frames.
    """

    def __init__(self):
        self._lines: Dict[int, CountingLine] = {}
        self._results: Dict[int, CountResult] = {}
        # Track the last known side for each (line_id, track_id) pair
        self._track_sides: Dict[Tuple[int, int], float] = {}
        # Set of (line_id, track_id) pairs already counted to avoid double-counting
        self._counted: Dict[int, Set[int]] = {}

    def add_line(self, line: CountingLine) -> None:
        """Register a new counting line."""
        self._lines[line.line_id] = line
        self._results[line.line_id] = CountResult()
        self._counted[line.line_id] = set()

    def remove_line(self, line_id: int) -> None:
        """Remove a counting line."""
        self._lines.pop(line_id, None)
        self._results.pop(line_id, None)
        self._counted.pop(line_id, None)
        # Clean up track sides
        to_remove = [k for k in self._track_sides if k[0] == line_id]
        for k in to_remove:
            del self._track_sides[k]

    def update(self, tracks: List[Track]) -> Dict[int, CountResult]:
        """Update counts based on current track positions.

        Parameters
        ----------
        tracks : list of Track
            Currently active tracks with confirmed state.

        Returns
        -------
        Dict mapping line_id to CountResult with updated totals.
        """
        for line_id, line in self._lines.items():
            result = self._results[line_id]

            # Track which track_ids are currently active
            active_track_ids = set()

            for track in tracks:
                if not track.is_confirmed():
                    continue

                tid = track.track_id
                active_track_ids.add(tid)

                # Get normalised centre position
                cx, cy = track.center
                # Compute signed distance from the line
                side = self._cross_product_sign(line.p1, line.p2, (cx, cy))

                key = (line_id, tid)
                prev_side = self._track_sides.get(key)

                if prev_side is not None and prev_side != 0 and side != 0:
                    # Check for crossing (sign change)
                    if prev_side * side < 0:
                        # Determine direction
                        direction = "in" if side > 0 else "out"

                        if tid not in self._counted[line_id]:
                            if line.direction == "both" or line.direction == direction:
                                if direction == "in":
                                    result.total_in += 1
                                    result.class_counts_in[track.class_name] = (
                                        result.class_counts_in.get(track.class_name, 0) + 1
                                    )
                                else:
                                    result.total_out += 1
                                    result.class_counts_out[track.class_name] = (
                                        result.class_counts_out.get(track.class_name, 0) + 1
                                    )

                                self._counted[line_id].add(tid)
                                result.last_updated = time.time()

                                logger.debug(
                                    "Track %d crossed line %d (%s): %s",
                                    tid, line_id, line.name, direction,
                                )

                self._track_sides[key] = side

            # Clean up stale entries for tracks no longer active
            stale_keys = [
                k for k in self._track_sides
                if k[0] == line_id and k[1] not in active_track_ids
            ]
            for k in stale_keys:
                del self._track_sides[k]
                self._counted[line_id].discard(k[1])

        return dict(self._results)

    @staticmethod
    def _cross_product_sign(
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        point: Tuple[float, float],
    ) -> float:
        """Compute the sign of the cross product (p2-p1) x (point-p1).

        Positive means point is on the left side of the line (p1 -> p2).
        Negative means on the right side.
        Zero means on the line.
        """
        d = (p2[0] - p1[0]) * (point[1] - p1[1]) - (p2[1] - p1[1]) * (point[0] - p1[0])
        if abs(d) < 1e-9:
            return 0.0
        return 1.0 if d > 0 else -1.0

    def get_result(self, line_id: int) -> Optional[CountResult]:
        return self._results.get(line_id)

    def reset(self, line_id: Optional[int] = None) -> None:
        """Reset count results for a specific line or all lines."""
        if line_id is not None:
            self._results[line_id] = CountResult()
            self._counted[line_id] = set()
        else:
            for lid in self._results:
                self._results[lid] = CountResult()
                self._counted[lid] = set()


class ZoneCounter:
    """Counts objects currently inside polygon zones and tracks entry/exit events."""

    def __init__(self):
        self._zones: Dict[int, CountingZone] = {}
        self._results: Dict[int, CountResult] = {}
        # Set of track_ids currently inside each zone
        self._inside: Dict[int, Set[int]] = {}
        self._track_classes: Dict[int, str] = {}

    def add_zone(self, zone: CountingZone) -> None:
        self._zones[zone.zone_id] = zone
        self._results[zone.zone_id] = CountResult()
        self._inside[zone.zone_id] = set()

    def remove_zone(self, zone_id: int) -> None:
        self._zones.pop(zone_id, None)
        self._results.pop(zone_id, None)
        self._inside.pop(zone_id, None)

    def update(self, tracks: List[Track]) -> Dict[int, CountResult]:
        """Update zone counts based on current track positions."""
        for zone_id, zone in self._zones.items():
            result = self._results[zone_id]
            currently_inside: Set[int] = set()

            for track in tracks:
                if not track.is_confirmed():
                    continue

                cx, cy = track.center
                self._track_classes[track.track_id] = track.class_name

                if self._point_in_polygon((cx, cy), zone.points):
                    currently_inside.add(track.track_id)

                    # New entry
                    if track.track_id not in self._inside[zone_id]:
                        result.total_in += 1
                        cls = track.class_name
                        result.class_counts_in[cls] = result.class_counts_in.get(cls, 0) + 1

            # Detect exits
            exited = self._inside[zone_id] - currently_inside
            for tid in exited:
                result.total_out += 1
                cls = self._track_classes.get(tid, "unknown")
                result.class_counts_out[cls] = result.class_counts_out.get(cls, 0) + 1

            # Update current inside count
            self._inside[zone_id] = currently_inside
            result.current_inside = len(currently_inside)

            # Class breakdown of currently inside
            class_inside: Dict[str, int] = defaultdict(int)
            for tid in currently_inside:
                cls = self._track_classes.get(tid, "unknown")
                class_inside[cls] += 1
            result.class_counts_inside = dict(class_inside)

            result.last_updated = time.time()

        return dict(self._results)

    @staticmethod
    def _point_in_polygon(
        point: Tuple[float, float], polygon: List[Tuple[float, float]]
    ) -> bool:
        """Ray-casting algorithm for point-in-polygon testing."""
        x, y = point
        n = len(polygon)
        if n < 3:
            return False

        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = polygon[i]
            xj, yj = polygon[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
        return inside

    def get_result(self, zone_id: int) -> Optional[CountResult]:
        return self._results.get(zone_id)

    def get_tracks_in_zone(self, zone_id: int) -> Set[int]:
        return self._inside.get(zone_id, set())

    def reset(self, zone_id: Optional[int] = None) -> None:
        if zone_id is not None:
            self._results[zone_id] = CountResult()
            self._inside[zone_id] = set()
        else:
            for zid in self._results:
                self._results[zid] = CountResult()
                self._inside[zid] = set()
