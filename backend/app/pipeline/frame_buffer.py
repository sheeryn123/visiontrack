"""Thread-safe frame buffer implementing a producer-consumer queue.

Controls frame rate, drops stale frames to prevent memory buildup, and
provides backpressure when the consumer cannot keep up.
"""

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional, Tuple

import numpy as np

from app.pipeline.frame_decoder import FrameMetadata

logger = logging.getLogger(__name__)


@dataclass
class BufferConfig:
    """Configuration for the frame buffer."""
    max_size: int = 30
    target_fps: float = 30.0
    drop_policy: str = "newest"  # "newest" drops incoming, "oldest" drops from queue
    blocking_timeout: float = 1.0
    stats_interval: float = 10.0  # seconds between stats logging


@dataclass
class BufferStats:
    """Runtime statistics for the frame buffer."""
    frames_produced: int = 0
    frames_consumed: int = 0
    frames_dropped: int = 0
    current_size: int = 0
    avg_latency_ms: float = 0.0
    effective_fps: float = 0.0
    _latency_samples: list = field(default_factory=list)
    _fps_timestamps: list = field(default_factory=list)


class FrameBuffer:
    """Thread-safe producer-consumer frame queue with FPS control.

    The producer thread pushes frames into the buffer; the consumer thread
    pulls them out at a controlled rate. If the buffer fills up, the
    configured drop policy decides which frames to discard.
    """

    def __init__(self, config: Optional[BufferConfig] = None):
        self._config = config or BufferConfig()
        self._queue: deque = deque(maxlen=self._config.max_size)
        self._lock = threading.Lock()
        self._not_empty = threading.Condition(self._lock)
        self._not_full = threading.Condition(self._lock)
        self._running = False
        self._stats = BufferStats()
        self._frame_interval = 1.0 / max(1.0, self._config.target_fps)
        self._last_produce_time = 0.0
        self._last_consume_time = 0.0
        self._last_stats_time = time.time()
        self._on_frame_callback: Optional[Callable] = None

    @property
    def stats(self) -> BufferStats:
        with self._lock:
            self._stats.current_size = len(self._queue)
            self._update_effective_fps()
            return self._stats

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._queue)

    def start(self) -> None:
        """Start accepting frames."""
        self._running = True
        logger.info(
            "Frame buffer started (max_size=%d, target_fps=%.1f, drop=%s)",
            self._config.max_size,
            self._config.target_fps,
            self._config.drop_policy,
        )

    def stop(self) -> None:
        """Stop the buffer and wake any waiting threads."""
        self._running = False
        with self._not_empty:
            self._not_empty.notify_all()
        with self._not_full:
            self._not_full.notify_all()
        logger.info(
            "Frame buffer stopped. Stats: produced=%d consumed=%d dropped=%d",
            self._stats.frames_produced,
            self._stats.frames_consumed,
            self._stats.frames_dropped,
        )

    def clear(self) -> None:
        """Remove all frames from the buffer."""
        with self._lock:
            self._queue.clear()
            self._not_full.notify_all()

    def set_on_frame(self, callback: Callable) -> None:
        """Register a callback invoked whenever a frame is successfully consumed."""
        self._on_frame_callback = callback

    def produce(
        self,
        frame: np.ndarray,
        metadata: FrameMetadata,
    ) -> bool:
        """Add a frame to the buffer.

        Applies FPS throttling and the configured drop policy.
        Returns True if the frame was added, False if dropped.
        """
        if not self._running:
            return False

        # FPS throttling: skip frame if we're producing too fast
        now = time.time()
        elapsed = now - self._last_produce_time
        if elapsed < self._frame_interval * 0.8:
            self._stats.frames_dropped += 1
            return False

        with self._lock:
            if len(self._queue) >= self._config.max_size:
                if self._config.drop_policy == "oldest":
                    dropped = self._queue.popleft()
                    self._stats.frames_dropped += 1
                    logger.debug("Dropped oldest frame %d", dropped[1].frame_number)
                else:
                    self._stats.frames_dropped += 1
                    logger.debug(
                        "Buffer full, dropping incoming frame %d",
                        metadata.frame_number,
                    )
                    return False

            self._queue.append((frame, metadata, now))
            self._stats.frames_produced += 1
            self._last_produce_time = now
            self._not_empty.notify()

        self._maybe_log_stats()
        return True

    def consume(
        self,
        timeout: Optional[float] = None,
    ) -> Tuple[Optional[np.ndarray], Optional[FrameMetadata]]:
        """Remove and return the next frame from the buffer.

        Blocks up to *timeout* seconds if the buffer is empty.
        Returns (None, None) if the buffer is stopped or times out.
        """
        if timeout is None:
            timeout = self._config.blocking_timeout

        with self._not_empty:
            while len(self._queue) == 0:
                if not self._running:
                    return None, None
                waited = self._not_empty.wait(timeout=timeout)
                if not waited:
                    return None, None

            frame, metadata, produce_time = self._queue.popleft()

        # Track latency
        now = time.time()
        latency_ms = (now - produce_time) * 1000.0
        self._stats._latency_samples.append(latency_ms)
        if len(self._stats._latency_samples) > 100:
            self._stats._latency_samples = self._stats._latency_samples[-100:]
        self._stats.avg_latency_ms = sum(self._stats._latency_samples) / len(
            self._stats._latency_samples
        )

        self._stats.frames_consumed += 1
        self._stats._fps_timestamps.append(now)
        self._last_consume_time = now

        with self._not_full:
            self._not_full.notify()

        if self._on_frame_callback:
            try:
                self._on_frame_callback(frame, metadata)
            except Exception as e:
                logger.error("Frame callback error: %s", e)

        return frame, metadata

    def _update_effective_fps(self) -> None:
        """Calculate effective consumer FPS from recent timestamps."""
        timestamps = self._stats._fps_timestamps
        if len(timestamps) < 2:
            self._stats.effective_fps = 0.0
            return
        # Keep only last 5 seconds of timestamps
        cutoff = time.time() - 5.0
        timestamps = [t for t in timestamps if t > cutoff]
        self._stats._fps_timestamps = timestamps
        if len(timestamps) < 2:
            self._stats.effective_fps = 0.0
            return
        duration = timestamps[-1] - timestamps[0]
        if duration > 0:
            self._stats.effective_fps = (len(timestamps) - 1) / duration
        else:
            self._stats.effective_fps = 0.0

    def _maybe_log_stats(self) -> None:
        """Log buffer statistics periodically."""
        now = time.time()
        if now - self._last_stats_time >= self._config.stats_interval:
            s = self.stats
            logger.info(
                "Buffer stats: size=%d produced=%d consumed=%d dropped=%d "
                "latency=%.1fms fps=%.1f",
                s.current_size,
                s.frames_produced,
                s.frames_consumed,
                s.frames_dropped,
                s.avg_latency_ms,
                s.effective_fps,
            )
            self._last_stats_time = now
