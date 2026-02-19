"""Frame decoder: opens video sources (RTSP, file, webcam) and yields frames.

Handles automatic reconnection for RTSP streams and provides frame metadata
(timestamp, frame number, resolution).
"""

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class SourceType(str, Enum):
    RTSP = "rtsp"
    FILE = "file"
    WEBCAM = "webcam"


@dataclass
class FrameMetadata:
    """Metadata attached to each decoded frame."""
    frame_number: int
    timestamp: float
    source_fps: float
    width: int
    height: int
    source_type: SourceType


@dataclass
class DecoderConfig:
    """Configuration for the frame decoder."""
    source_url: str
    source_type: SourceType = SourceType.RTSP
    reconnect_delay: float = 2.0
    max_reconnect_attempts: int = 10
    connection_timeout: float = 10.0
    read_timeout: float = 5.0
    rtsp_transport: str = "tcp"  # tcp or udp


class FrameDecoder:
    """Opens a video source and provides frame-by-frame access.

    Supports RTSP streams with automatic reconnection, local video files,
    and webcam devices. Thread-safe for single-consumer usage.
    """

    def __init__(self, config: DecoderConfig):
        self._config = config
        self._cap: Optional[cv2.VideoCapture] = None
        self._frame_number: int = 0
        self._source_fps: float = 30.0
        self._width: int = 0
        self._height: int = 0
        self._is_open: bool = False
        self._reconnect_count: int = 0
        self._last_frame_time: float = 0.0

    @property
    def is_open(self) -> bool:
        return self._is_open and self._cap is not None and self._cap.isOpened()

    @property
    def resolution(self) -> Tuple[int, int]:
        return (self._width, self._height)

    @property
    def fps(self) -> float:
        return self._source_fps

    @property
    def frame_count(self) -> int:
        return self._frame_number

    def open(self) -> bool:
        """Open the video source. Returns True on success."""
        try:
            source = self._resolve_source()
            self._cap = cv2.VideoCapture(source)

            if self._config.source_type == SourceType.RTSP:
                self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if self._config.rtsp_transport == "tcp":
                    self._cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"H264"))

            # Wait for connection with timeout
            start_time = time.time()
            while not self._cap.isOpened():
                if time.time() - start_time > self._config.connection_timeout:
                    logger.error(
                        "Connection timeout for source: %s", self._config.source_url
                    )
                    return False
                time.sleep(0.1)

            self._read_source_properties()
            self._is_open = True
            self._reconnect_count = 0
            self._frame_number = 0
            logger.info(
                "Opened source %s (%dx%d @ %.1f FPS)",
                self._config.source_url,
                self._width,
                self._height,
                self._source_fps,
            )
            return True

        except Exception as e:
            logger.error("Failed to open source %s: %s", self._config.source_url, e)
            self._is_open = False
            return False

    def _resolve_source(self):
        """Convert the source URL to a cv2.VideoCapture-compatible value."""
        if self._config.source_type == SourceType.WEBCAM:
            try:
                return int(self._config.source_url)
            except ValueError:
                return 0
        elif self._config.source_type == SourceType.RTSP:
            url = self._config.source_url
            if not url.startswith("rtsp://"):
                url = f"rtsp://{url}"
            return url
        else:
            return self._config.source_url

    def _read_source_properties(self) -> None:
        """Read FPS, width, and height from the opened capture."""
        if self._cap is None:
            return
        self._source_fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        self._width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        # Sanity checks
        if self._source_fps <= 0 or self._source_fps > 240:
            self._source_fps = 30.0
        if self._width <= 0:
            self._width = 640
        if self._height <= 0:
            self._height = 480

    def read(self) -> Tuple[Optional[np.ndarray], Optional[FrameMetadata]]:
        """Read the next frame from the source.

        Returns (frame, metadata) on success, or (None, None) on failure.
        Will attempt automatic reconnection for RTSP sources.
        """
        if not self.is_open:
            if not self._attempt_reconnect():
                return None, None

        ret, frame = self._cap.read()

        if not ret or frame is None:
            if self._config.source_type == SourceType.FILE:
                logger.info("End of file reached for %s", self._config.source_url)
                self._is_open = False
                return None, None

            logger.warning("Failed to read frame from %s", self._config.source_url)
            if self._attempt_reconnect():
                ret, frame = self._cap.read()
                if not ret or frame is None:
                    return None, None
            else:
                return None, None

        self._frame_number += 1
        current_time = time.time()
        self._last_frame_time = current_time

        metadata = FrameMetadata(
            frame_number=self._frame_number,
            timestamp=current_time,
            source_fps=self._source_fps,
            width=frame.shape[1],
            height=frame.shape[0],
            source_type=self._config.source_type,
        )

        return frame, metadata

    def _attempt_reconnect(self) -> bool:
        """Try to reconnect to the source after a failure."""
        if self._config.source_type == SourceType.FILE:
            return False

        while self._reconnect_count < self._config.max_reconnect_attempts:
            self._reconnect_count += 1
            logger.info(
                "Reconnection attempt %d/%d for %s",
                self._reconnect_count,
                self._config.max_reconnect_attempts,
                self._config.source_url,
            )
            time.sleep(self._config.reconnect_delay)

            self.release()
            if self.open():
                logger.info("Reconnected to %s", self._config.source_url)
                return True

        logger.error(
            "Max reconnection attempts reached for %s", self._config.source_url
        )
        return False

    def seek(self, frame_number: int) -> bool:
        """Seek to a specific frame number (file sources only)."""
        if self._config.source_type != SourceType.FILE or self._cap is None:
            return False

        self._cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        self._frame_number = frame_number
        return True

    def get_total_frames(self) -> int:
        """Return total frame count for file sources, 0 for streams."""
        if self._cap is None or self._config.source_type != SourceType.FILE:
            return 0
        return int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))

    def release(self) -> None:
        """Release the video capture resource."""
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        self._is_open = False

    def __del__(self):
        self.release()

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()
        return False
