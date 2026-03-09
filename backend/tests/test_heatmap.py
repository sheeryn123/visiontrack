"""Tests for heatmap generation and temporal decay.

Verifies Gaussian kernel creation, grid accumulation, decay behaviour,
rendering, grid data export, merge, and reset.
"""

from unittest.mock import MagicMock

import numpy as np
import pytest

from app.analytics.heatmap import HeatmapConfig, HeatmapGenerator
from app.tracking.track import Track, TrackState


def _mock_track(cx_norm, cy_norm, confirmed=True):
    track = MagicMock(spec=Track)
    track.center = (cx_norm, cy_norm)
    track.is_confirmed.return_value = confirmed
    return track


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------

class TestHeatmapInit:
    def test_grid_starts_at_zero(self):
        gen = HeatmapGenerator()
        assert gen.max_value == pytest.approx(0.0)
        assert gen.frame_count == 0
        assert gen.total_points == 0

    def test_custom_config(self):
        cfg = HeatmapConfig(width=80, height=60, decay_rate=0.99)
        gen = HeatmapGenerator(config=cfg)
        assert gen._grid.shape == (60, 80)


# ---------------------------------------------------------------------------
# Gaussian kernel
# ---------------------------------------------------------------------------

class TestGaussianKernel:
    def test_kernel_shape(self):
        cfg = HeatmapConfig(kernel_size=15, gaussian_sigma=3.0)
        gen = HeatmapGenerator(config=cfg)
        assert gen._kernel.shape == (15, 15)

    def test_kernel_sums_to_one(self):
        gen = HeatmapGenerator()
        assert gen._kernel.sum() == pytest.approx(1.0, rel=1e-5)

    def test_even_kernel_size_adjusted(self):
        cfg = HeatmapConfig(kernel_size=14)
        gen = HeatmapGenerator(config=cfg)
        assert gen._kernel.shape[0] == 15  # rounded to odd


# ---------------------------------------------------------------------------
# Update and accumulation
# ---------------------------------------------------------------------------

class TestHeatmapUpdate:
    def test_single_track_increases_grid(self):
        gen = HeatmapGenerator()
        track = _mock_track(0.5, 0.5)
        gen.update([track])
        assert gen.max_value > 0
        assert gen.total_points == 1

    def test_unconfirmed_tracks_ignored(self):
        gen = HeatmapGenerator()
        track = _mock_track(0.5, 0.5, confirmed=False)
        gen.update([track])
        assert gen.max_value == pytest.approx(0.0)

    def test_multiple_tracks_accumulate(self):
        gen = HeatmapGenerator()
        tracks = [_mock_track(0.3, 0.3), _mock_track(0.7, 0.7)]
        gen.update(tracks)
        assert gen.total_points == 2

    def test_same_position_reinforces(self):
        gen = HeatmapGenerator()
        track = _mock_track(0.5, 0.5)
        gen.update([track])
        val_after_one = gen.max_value
        gen.update([track])
        assert gen.max_value > val_after_one

    def test_frame_count_increments(self):
        gen = HeatmapGenerator()
        gen.update([])
        gen.update([])
        assert gen.frame_count == 2


# ---------------------------------------------------------------------------
# Temporal decay
# ---------------------------------------------------------------------------

class TestHeatmapDecay:
    def test_decay_reduces_values(self):
        cfg = HeatmapConfig(decay_rate=0.5)
        gen = HeatmapGenerator(config=cfg)

        track = _mock_track(0.5, 0.5)
        gen.update([track])
        val_after_update = gen.max_value

        gen.update([])  # no tracks, only decay
        assert gen.max_value < val_after_update

    def test_no_decay_at_rate_one(self):
        cfg = HeatmapConfig(decay_rate=1.0)
        gen = HeatmapGenerator(config=cfg)

        track = _mock_track(0.5, 0.5)
        gen.update([track])
        val = gen.max_value

        gen.update([])
        assert gen.max_value == pytest.approx(val)


# ---------------------------------------------------------------------------
# Grid data export
# ---------------------------------------------------------------------------

class TestHeatmapExport:
    def test_get_grid_data_shape(self):
        cfg = HeatmapConfig(width=10, height=8)
        gen = HeatmapGenerator(config=cfg)
        data = gen.get_grid_data()
        assert len(data) == 8
        assert len(data[0]) == 10

    def test_get_grid_data_normalised(self):
        gen = HeatmapGenerator()
        track = _mock_track(0.5, 0.5)
        gen.update([track])
        data = gen.get_grid_data()
        flat = [v for row in data for v in row]
        assert max(flat) == pytest.approx(1.0)
        assert min(flat) >= 0.0


# ---------------------------------------------------------------------------
# Merge
# ---------------------------------------------------------------------------

class TestHeatmapMerge:
    def test_merge_adds_grids(self):
        cfg = HeatmapConfig(width=20, height=15)
        gen1 = HeatmapGenerator(config=cfg)
        gen2 = HeatmapGenerator(config=cfg)

        gen1.update([_mock_track(0.3, 0.3)])
        gen2.update([_mock_track(0.7, 0.7)])

        val1_before = gen1.max_value
        gen1.merge(gen2)
        assert gen1.total_points == 2


# ---------------------------------------------------------------------------
# Reset
# ---------------------------------------------------------------------------

class TestHeatmapReset:
    def test_reset_clears_grid(self):
        gen = HeatmapGenerator()
        gen.update([_mock_track(0.5, 0.5)])
        gen.reset()
        assert gen.max_value == 0.0
        assert gen.frame_count == 0
        assert gen.total_points == 0
