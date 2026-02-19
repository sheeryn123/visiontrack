"""Frame preprocessor: resize, letterbox padding, normalisation, colour-space conversion.

Prepares raw frames from the decoder for YOLOv8 inference while preserving
aspect ratio and providing inverse transforms to map detections back to
original coordinates.
"""

import logging
from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class PreprocessConfig:
    """Configuration for frame preprocessing."""
    target_width: int = 640
    target_height: int = 640
    letterbox: bool = True
    letterbox_color: Tuple[int, int, int] = (114, 114, 114)
    normalize: bool = True
    to_rgb: bool = True
    scale_factor: float = 1.0 / 255.0
    dtype: str = "float32"


@dataclass
class PreprocessResult:
    """Result of preprocessing a single frame."""
    frame: np.ndarray  # preprocessed frame
    original_shape: Tuple[int, int]  # (height, width)
    target_shape: Tuple[int, int]  # (height, width) after resize
    scale: float  # scale factor applied
    pad_top: int  # top letterbox padding
    pad_left: int  # left letterbox padding
    pad_bottom: int  # bottom letterbox padding
    pad_right: int  # right letterbox padding


class FramePreprocessor:
    """Handles all frame preprocessing before inference.

    Supports letterbox resizing (preserving aspect ratio), normalisation
    to [0, 1], and BGR-to-RGB conversion. Provides coordinate transform
    methods to map detection results back to original frame coordinates.
    """

    def __init__(self, config: Optional[PreprocessConfig] = None):
        self._config = config or PreprocessConfig()

    @property
    def target_size(self) -> Tuple[int, int]:
        return (self._config.target_width, self._config.target_height)

    def process(self, frame: np.ndarray) -> PreprocessResult:
        """Preprocess a single BGR frame for model inference.

        Steps:
        1. Letterbox resize (preserve aspect ratio, pad to target size)
        2. BGR -> RGB conversion (if enabled)
        3. Normalise pixel values to [0, 1] (if enabled)
        4. Convert to configured dtype
        """
        original_h, original_w = frame.shape[:2]
        target_w, target_h = self._config.target_width, self._config.target_height

        if self._config.letterbox:
            processed, scale, pad_top, pad_left, pad_bottom, pad_right = self._letterbox(
                frame, target_w, target_h
            )
        else:
            processed = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
            scale = min(target_w / original_w, target_h / original_h)
            pad_top = pad_left = pad_bottom = pad_right = 0

        # Colour space conversion
        if self._config.to_rgb:
            processed = cv2.cvtColor(processed, cv2.COLOR_BGR2RGB)

        # Normalisation
        if self._config.normalize:
            processed = processed.astype(np.float32) * self._config.scale_factor
        else:
            processed = processed.astype(getattr(np, self._config.dtype))

        return PreprocessResult(
            frame=processed,
            original_shape=(original_h, original_w),
            target_shape=(target_h, target_w),
            scale=scale,
            pad_top=pad_top,
            pad_left=pad_left,
            pad_bottom=pad_bottom,
            pad_right=pad_right,
        )

    def _letterbox(
        self,
        frame: np.ndarray,
        target_w: int,
        target_h: int,
    ) -> Tuple[np.ndarray, float, int, int, int, int]:
        """Resize frame with letterbox padding to preserve aspect ratio.

        Returns (padded_frame, scale, pad_top, pad_left, pad_bottom, pad_right).
        """
        h, w = frame.shape[:2]

        # Calculate scale to fit within target while preserving aspect ratio
        scale = min(target_w / w, target_h / h)
        new_w = int(round(w * scale))
        new_h = int(round(h * scale))

        # Resize to computed dimensions
        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        # Calculate padding to reach exact target size
        pad_w = target_w - new_w
        pad_h = target_h - new_h
        pad_top = pad_h // 2
        pad_bottom = pad_h - pad_top
        pad_left = pad_w // 2
        pad_right = pad_w - pad_left

        # Apply padding
        padded = cv2.copyMakeBorder(
            resized,
            pad_top,
            pad_bottom,
            pad_left,
            pad_right,
            cv2.BORDER_CONSTANT,
            value=self._config.letterbox_color,
        )

        return padded, scale, pad_top, pad_left, pad_bottom, pad_right

    def transform_to_original(
        self,
        bbox: Tuple[float, float, float, float],
        preprocess_result: PreprocessResult,
    ) -> Tuple[float, float, float, float]:
        """Map a bounding box from preprocessed coordinates back to original frame coords.

        Parameters
        ----------
        bbox : (x1, y1, x2, y2) in preprocessed pixel coordinates.
        preprocess_result : the PreprocessResult from the same frame.

        Returns
        -------
        (x1, y1, x2, y2) in original frame pixel coordinates.
        """
        x1, y1, x2, y2 = bbox
        scale = preprocess_result.scale
        pad_left = preprocess_result.pad_left
        pad_top = preprocess_result.pad_top

        orig_x1 = (x1 - pad_left) / scale
        orig_y1 = (y1 - pad_top) / scale
        orig_x2 = (x2 - pad_left) / scale
        orig_y2 = (y2 - pad_top) / scale

        orig_h, orig_w = preprocess_result.original_shape
        orig_x1 = max(0.0, min(orig_x1, orig_w))
        orig_y1 = max(0.0, min(orig_y1, orig_h))
        orig_x2 = max(0.0, min(orig_x2, orig_w))
        orig_y2 = max(0.0, min(orig_y2, orig_h))

        return orig_x1, orig_y1, orig_x2, orig_y2

    def normalize_bbox(
        self,
        bbox: Tuple[float, float, float, float],
        width: int,
        height: int,
    ) -> Tuple[float, float, float, float]:
        """Normalise pixel-coordinate bounding box to [0, 1] range."""
        x1, y1, x2, y2 = bbox
        return (
            x1 / width,
            y1 / height,
            x2 / width,
            y2 / height,
        )

    def denormalize_bbox(
        self,
        bbox: Tuple[float, float, float, float],
        width: int,
        height: int,
    ) -> Tuple[float, float, float, float]:
        """Convert normalised [0, 1] bbox back to pixel coordinates."""
        x1, y1, x2, y2 = bbox
        return (
            x1 * width,
            y1 * height,
            x2 * width,
            y2 * height,
        )

    def batch_process(self, frames: list) -> Tuple[np.ndarray, list]:
        """Preprocess a batch of frames, returning a stacked array and metadata list.

        Returns (batch_array of shape [N, H, W, C], list of PreprocessResult).
        """
        results = [self.process(f) for f in frames]
        batch = np.stack([r.frame for r in results], axis=0)
        return batch, results
