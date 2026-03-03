"""Event bus: manages zone intrusion, classification, crowd threshold, and loitering events.

Provides a central event bus that components can publish events to.
Subscribers (notifiers, database loggers, WebSocket broadcasters) receive
events asynchronously.
"""

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


class EventType:
    """Standard event types emitted by VisionTrack."""
    ZONE_INTRUSION = "zone_intrusion"
    ZONE_EXIT = "zone_exit"
    LINE_CROSSING = "line_crossing"
    OBJECT_DETECTED = "object_detected"
    CROWD_THRESHOLD = "crowd_threshold"
    LOITERING = "loitering"
    SPEED_VIOLATION = "speed_violation"
    ANOMALY = "anomaly"
    CAMERA_CONNECTED = "camera_connected"
    CAMERA_DISCONNECTED = "camera_disconnected"
    TRACK_CREATED = "track_created"
    TRACK_LOST = "track_lost"
    DWELL_THRESHOLD = "dwell_threshold"


class Severity:
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Event:
    """A single event emitted by the analytics pipeline."""
    event_type: str
    severity: str = Severity.INFO
    camera_id: Optional[int] = None
    zone_id: Optional[int] = None
    title: str = ""
    description: str = ""
    track_ids: List[int] = field(default_factory=list)
    data: Dict[str, Any] = field(default_factory=dict)
    snapshot_path: Optional[str] = None
    timestamp: float = field(default_factory=time.time)

    @property
    def is_critical(self) -> bool:
        return self.severity == Severity.CRITICAL


# Type alias for event handlers
SyncHandler = Callable[["Event"], None]
AsyncHandler = Callable[["Event"], Coroutine]


class EventManager:
    """Central event bus for VisionTrack analytics events.

    Components publish events; subscribers receive them. Supports both
    synchronous and asynchronous handlers, per-type subscriptions, and
    global subscriptions (receive all events).
    """

    def __init__(self, max_history: int = 5000):
        self._sync_handlers: Dict[str, List[SyncHandler]] = defaultdict(list)
        self._async_handlers: Dict[str, List[AsyncHandler]] = defaultdict(list)
        self._global_sync_handlers: List[SyncHandler] = []
        self._global_async_handlers: List[AsyncHandler] = []
        self._history: List[Event] = []
        self._max_history = max_history
        self._event_counts: Dict[str, int] = defaultdict(int)
        self._suppressed: Dict[str, float] = {}  # event_type -> last_emit_time
        self._suppression_interval: float = 5.0  # min seconds between same type

    def subscribe(
        self,
        event_type: str,
        handler: SyncHandler,
    ) -> None:
        """Subscribe a synchronous handler to a specific event type."""
        self._sync_handlers[event_type].append(handler)
        logger.debug("Subscribed sync handler to %s", event_type)

    def subscribe_async(
        self,
        event_type: str,
        handler: AsyncHandler,
    ) -> None:
        """Subscribe an asynchronous handler to a specific event type."""
        self._async_handlers[event_type].append(handler)
        logger.debug("Subscribed async handler to %s", event_type)

    def subscribe_all(self, handler: SyncHandler) -> None:
        """Subscribe a handler to receive all event types."""
        self._global_sync_handlers.append(handler)

    def subscribe_all_async(self, handler: AsyncHandler) -> None:
        """Subscribe an async handler to receive all event types."""
        self._global_async_handlers.append(handler)

    def unsubscribe(self, event_type: str, handler: SyncHandler) -> None:
        """Remove a synchronous handler from a specific event type."""
        handlers = self._sync_handlers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    def publish(self, event: Event) -> None:
        """Publish an event to all matching subscribers (synchronous dispatch).

        Also stores the event in the internal history buffer.
        """
        # Rate limiting / suppression
        now = time.time()
        last = self._suppressed.get(event.event_type, 0.0)
        if now - last < self._suppression_interval and event.severity != Severity.CRITICAL:
            return

        self._suppressed[event.event_type] = now
        self._event_counts[event.event_type] += 1

        # Store in history
        self._history.append(event)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history // 2:]

        # Dispatch to type-specific handlers
        for handler in self._sync_handlers.get(event.event_type, []):
            try:
                handler(event)
            except Exception as e:
                logger.error("Event handler error for %s: %s", event.event_type, e)

        # Dispatch to global handlers
        for handler in self._global_sync_handlers:
            try:
                handler(event)
            except Exception as e:
                logger.error("Global event handler error: %s", e)

        logger.debug(
            "Published event: type=%s severity=%s camera=%s",
            event.event_type, event.severity, event.camera_id,
        )

    async def publish_async(self, event: Event) -> None:
        """Publish an event with async handler support."""
        # Rate limiting
        now = time.time()
        last = self._suppressed.get(event.event_type, 0.0)
        if now - last < self._suppression_interval and event.severity != Severity.CRITICAL:
            return

        self._suppressed[event.event_type] = now
        self._event_counts[event.event_type] += 1
        self._history.append(event)

        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history // 2:]

        # Sync handlers
        for handler in self._sync_handlers.get(event.event_type, []):
            try:
                handler(event)
            except Exception as e:
                logger.error("Event handler error: %s", e)

        for handler in self._global_sync_handlers:
            try:
                handler(event)
            except Exception as e:
                logger.error("Global handler error: %s", e)

        # Async handlers
        tasks = []
        for handler in self._async_handlers.get(event.event_type, []):
            tasks.append(handler(event))
        for handler in self._global_async_handlers:
            tasks.append(handler(event))

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for r in results:
                if isinstance(r, Exception):
                    logger.error("Async event handler error: %s", r)

    def create_zone_intrusion_event(
        self,
        camera_id: int,
        zone_id: int,
        zone_name: str,
        track_ids: List[int],
        count: int,
    ) -> Event:
        """Create and publish a zone intrusion event."""
        event = Event(
            event_type=EventType.ZONE_INTRUSION,
            severity=Severity.WARNING,
            camera_id=camera_id,
            zone_id=zone_id,
            title=f"Zone intrusion: {zone_name}",
            description=f"{count} object(s) detected in restricted zone '{zone_name}'",
            track_ids=track_ids,
            data={"zone_name": zone_name, "object_count": count},
        )
        self.publish(event)
        return event

    def create_crowd_event(
        self,
        camera_id: int,
        count: int,
        threshold: int,
    ) -> Event:
        severity = Severity.CRITICAL if count >= threshold * 1.5 else Severity.WARNING
        event = Event(
            event_type=EventType.CROWD_THRESHOLD,
            severity=severity,
            camera_id=camera_id,
            title=f"Crowd density alert: {count} objects",
            description=f"Object count ({count}) exceeds threshold ({threshold})",
            data={"count": count, "threshold": threshold},
        )
        self.publish(event)
        return event

    def create_loitering_event(
        self,
        camera_id: int,
        zone_id: Optional[int],
        track_id: int,
        duration: float,
        class_name: str,
    ) -> Event:
        event = Event(
            event_type=EventType.LOITERING,
            severity=Severity.WARNING,
            camera_id=camera_id,
            zone_id=zone_id,
            title=f"Loitering detected: {class_name} (Track {track_id})",
            description=f"Object lingering for {duration:.0f} seconds",
            track_ids=[track_id],
            data={"duration_seconds": duration, "class_name": class_name},
        )
        self.publish(event)
        return event

    @property
    def history(self) -> List[Event]:
        return list(self._history)

    @property
    def event_counts(self) -> Dict[str, int]:
        return dict(self._event_counts)

    def get_recent(
        self,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        camera_id: Optional[int] = None,
        limit: int = 50,
    ) -> List[Event]:
        """Query recent events with optional filters."""
        events = self._history
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if severity:
            events = [e for e in events if e.severity == severity]
        if camera_id is not None:
            events = [e for e in events if e.camera_id == camera_id]
        return events[-limit:]

    def set_suppression_interval(self, seconds: float) -> None:
        self._suppression_interval = max(0.0, seconds)

    def clear_history(self) -> None:
        self._history.clear()
        self._event_counts.clear()
