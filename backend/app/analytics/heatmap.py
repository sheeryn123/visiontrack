"""Accumulation-based heatmap generation with temporal decay.

Generates spatial occupancy heatmaps by accumulating track centre positions
over time, with configurable decay to weight recent activity more heavily.
"""

import logging
import os
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from app.tracking.track import Track

logger = logging.getLogger(__name__)


@dataclass
class HeatmapConfig:
    """Configuration for heatmap generation."""
    width: int = 160       # internal grid width (not output resolution)
    height: int = 120      # internal grid height
    decay_rate: float = 0.995  # per-frame exponential decay (0.99 = slow fade)
    gaussian_sigma: float = 3.0  # sigma of the Gaussian kernel for each point
    kernel_size: int = 15  # size of Gaussian kernel (must be odd)
    colormap: int = cv2.COLORMAP_JET
    normalize_output: bool = True
    output_width: int = 640
    output_height: int = 480


class HeatmapGenerator:
    """Generates spatial heatmaps from track positions.

    Maintains an accumulation grid where each tracked object's centre
    contributes a Gaussian blob per frame. A configurable decay factor
    is applied each frame so that old activity fades out.
    """

    def __init__(self, config: Optional[HeatmapConfig] = None):
        self._config = config or HeatmapConfig()
        self._grid = np.zeros(
            (self._config.height, self._config.width), dtype=np.float64
        )
        self._frame_count: int = 0
        self._total_points: int = 0
        self._kernel = self._create_gaussian_kernel()

    def _create_gaussian_kernel(self) -> np.ndarray:
        """Create a 2D Gaussian kernel for smearing detections."""
        size = self._config.kernel_size
        if size % 2 == 0:
            size += 1
        sigma = self._config.gaussian_sigma

        ax = np.arange(-size // 2 + 1, size // 2 + 1)
        xx, yy = np.meshgrid(ax, ax)
        kernel = np.exp(-(xx ** 2 + yy ** 2) / (2 * sigma ** 2))
        kernel = kernel / kernel.sum()
        return kernel

    def update(self, tracks: List[Track]) -> np.ndarray:
        """Accumulate track positions into the heatmap grid.

        Parameters
        ----------
        tracks : list of Track
            Active tracks for the current frame.

        Returns
        -------
        The current heatmap grid (internal resolution).
        """
        self._frame_count += 1

        # Apply temporal decay
        self._grid *= self._config.decay_rate

        # Add Gaussian blobs at each track centre
        for track in tracks:
            if not track.is_confirmed():
                continue

            cx, cy = track.center

            # Map normalised coordinates to grid coordinates
            gx = int(cx * self._config.width)
            gy = int(cy * self._config.height)

            # Clamp to grid bounds
            gx = max(0, min(gx, self._config.width - 1))
            gy = max(0, min(gy, self._config.height - 1))

            self._apply_kernel(gy, gx)
            self._total_points += 1

        return self._grid.copy()

    def _apply_kernel(self, cy: int, cx: int) -> None:
        """Apply Gaussian kernel at the given grid position."""
        ks = self._config.kernel_size
        half = ks // 2

        # Compute kernel bounds clipped to grid
        y_start = max(0, cy - half)
        y_end = min(self._config.height, cy + half + 1)
        x_start = max(0, cx - half)
        x_end = min(self._config.width, cx + half + 1)

        # Corresponding kernel bounds
        ky_start = y_start - (cy - half)
        ky_end = ky_start + (y_end - y_start)
        kx_start = x_start - (cx - half)
        kx_end = kx_start + (x_end - x_start)

        self._grid[y_start:y_end, x_start:x_end] += self._kernel[
            ky_start:ky_end, kx_start:kx_end
        ]

    def render(
        self,
        background: Optional[np.ndarray] = None,
        alpha: float = 0.6,
    ) -> np.ndarray:
        """Render the heatmap as a colour image, optionally overlaid on a background.

        Parameters
        ----------
        background : ndarray, optional
            BGR background image to overlay the heatmap on.
        alpha : float
            Opacity of the heatmap overlay.

        Returns
        -------
        BGR image of the heatmap.
        """
        grid = self._grid.copy()
        out_w = self._config.output_width
        out_h = self._config.output_height

        # Normalise to 0-255
        if self._config.normalize_output and grid.max() > 0:
            grid = grid / grid.max()
        grid = np.clip(grid * 255, 0, 255).astype(np.uint8)

        # Resize to output resolution
        grid_resized = cv2.resize(grid, (out_w, out_h), interpolation=cv2.INTER_LINEAR)

        # Apply colormap
        heatmap_colored = cv2.applyColorMap(grid_resized, self._config.colormap)

        if background is not None:
            bg = cv2.resize(background, (out_w, out_h))
            # Only overlay where heatmap has significant values
            mask = grid_resized > 10
            mask_3ch = np.stack([mask] * 3, axis=-1)
            output = bg.copy()
            output[mask_3ch] = cv2.addWeighted(
                bg, 1 - alpha, heatmap_colored, alpha, 0
            )[mask_3ch]
            return output

        return heatmap_colored

    def save(self, filepath: str, background: Optional[np.ndarray] = None) -> str:
        """Render and save the heatmap to a file."""
        image = self.render(background)
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        cv2.imwrite(filepath, image)
        logger.info("Heatmap saved to %s", filepath)
        return filepath

    def get_grid_data(self) -> List[List[float]]:
        """Return the raw heatmap grid as a nested list for JSON serialisation."""
        if self._grid.max() > 0:
            normalised = self._grid / self._grid.max()
        else:
            normalised = self._grid
        return normalised.tolist()

    @property
    def max_value(self) -> float:
        return float(self._grid.max())

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def total_points(self) -> int:
        return self._total_points

    def reset(self) -> None:
        """Clear the heatmap grid."""
        self._grid.fill(0.0)
        self._frame_count = 0
        self._total_points = 0

    def merge(self, other: "HeatmapGenerator") -> None:
        """Merge another heatmap's grid into this one (additive)."""
        if other._config.width != self._config.width or other._config.height != self._config.height:
            # Resize the other grid to match
            resized = cv2.resize(
                other._grid,
                (self._config.width, self._config.height),
                interpolation=cv2.INTER_LINEAR,
            )
            self._grid += resized
        else:
            self._grid += other._grid
        self._total_points += other._total_points
