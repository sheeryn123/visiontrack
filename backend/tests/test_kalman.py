"""Tests for Kalman filter: initiate, predict, update, gating distance,
and multi-predict. Verifies the constant-velocity motion model and
covariance propagation.
"""

import numpy as np
import pytest

from app.tracking.kalman_filter import KalmanFilter


@pytest.fixture
def kf() -> KalmanFilter:
    return KalmanFilter()


@pytest.fixture
def initial_measurement() -> np.ndarray:
    """A measurement in (cx, cy, aspect_ratio, height) format."""
    return np.array([320.0, 240.0, 0.5, 100.0])


# ---------------------------------------------------------------------------
# Initiate
# ---------------------------------------------------------------------------

class TestInitiate:
    def test_returns_correct_shapes(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        assert mean.shape == (8,)
        assert cov.shape == (8, 8)

    def test_position_matches_measurement(self, kf, initial_measurement):
        mean, _ = kf.initiate(initial_measurement)
        np.testing.assert_array_almost_equal(mean[:4], initial_measurement)

    def test_initial_velocity_is_zero(self, kf, initial_measurement):
        mean, _ = kf.initiate(initial_measurement)
        np.testing.assert_array_almost_equal(mean[4:], np.zeros(4))

    def test_covariance_is_diagonal(self, kf, initial_measurement):
        _, cov = kf.initiate(initial_measurement)
        off_diag = cov - np.diag(np.diag(cov))
        np.testing.assert_array_almost_equal(off_diag, np.zeros((8, 8)))

    def test_covariance_positive_diagonal(self, kf, initial_measurement):
        _, cov = kf.initiate(initial_measurement)
        assert np.all(np.diag(cov) > 0)


# ---------------------------------------------------------------------------
# Predict
# ---------------------------------------------------------------------------

class TestPredict:
    def test_predict_shapes(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        pred_mean, pred_cov = kf.predict(mean, cov)
        assert pred_mean.shape == (8,)
        assert pred_cov.shape == (8, 8)

    def test_position_advances_by_velocity(self, kf):
        """With velocity vx=10, the cx should increase by 10 after predict."""
        mean = np.array([100.0, 200.0, 0.5, 80.0, 10.0, -5.0, 0.0, 0.0])
        cov = np.eye(8) * 1.0
        pred_mean, _ = kf.predict(mean, cov)
        assert pred_mean[0] == pytest.approx(110.0)
        assert pred_mean[1] == pytest.approx(195.0)

    def test_velocity_unchanged_by_predict(self, kf):
        mean = np.array([100.0, 200.0, 0.5, 80.0, 10.0, -5.0, 0.01, 0.5])
        cov = np.eye(8) * 1.0
        pred_mean, _ = kf.predict(mean, cov)
        assert pred_mean[4] == pytest.approx(10.0)
        assert pred_mean[5] == pytest.approx(-5.0)

    def test_covariance_grows_after_predict(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        _, pred_cov = kf.predict(mean, cov)
        # Covariance trace should increase due to process noise
        assert np.trace(pred_cov) > np.trace(cov)

    def test_multiple_predicts_grow_uncertainty(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        traces = [np.trace(cov)]
        for _ in range(10):
            mean, cov = kf.predict(mean, cov)
            traces.append(np.trace(cov))
        # Trace should monotonically increase
        for i in range(1, len(traces)):
            assert traces[i] > traces[i - 1]


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

class TestUpdate:
    def test_update_reduces_covariance(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        pred_mean, pred_cov = kf.predict(mean, cov)
        updated_mean, updated_cov = kf.update(
            pred_mean, pred_cov, initial_measurement
        )
        assert np.trace(updated_cov) < np.trace(pred_cov)

    def test_update_moves_mean_toward_measurement(self, kf):
        mean = np.array([100.0, 200.0, 0.5, 80.0, 0.0, 0.0, 0.0, 0.0])
        cov = np.eye(8) * 100.0
        measurement = np.array([120.0, 180.0, 0.5, 85.0])
        updated_mean, _ = kf.update(mean, cov, measurement)
        # Updated cx should be between 100 and 120
        assert 100.0 < updated_mean[0] < 120.0
        # Updated cy should be between 180 and 200
        assert 180.0 < updated_mean[1] < 200.0

    def test_predict_update_cycle_converges(self, kf):
        """After many predict-update cycles with the same measurement,
        the mean should converge to the measurement value."""
        measurement = np.array([300.0, 200.0, 0.6, 120.0])
        mean, cov = kf.initiate(measurement)

        for _ in range(50):
            mean, cov = kf.predict(mean, cov)
            mean, cov = kf.update(mean, cov, measurement)

        np.testing.assert_array_almost_equal(mean[:4], measurement, decimal=1)


# ---------------------------------------------------------------------------
# Gating distance
# ---------------------------------------------------------------------------

class TestGatingDistance:
    def test_zero_distance_for_identical_measurement(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        dist = kf.gating_distance(mean, cov, initial_measurement.reshape(1, 4))
        assert dist[0] == pytest.approx(0.0, abs=1e-6)

    def test_faraway_measurement_has_large_distance(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        far_measurement = np.array([[9999.0, 9999.0, 10.0, 500.0]])
        dist = kf.gating_distance(mean, cov, far_measurement)
        assert dist[0] > 100

    def test_position_only_mode(self, kf, initial_measurement):
        mean, cov = kf.initiate(initial_measurement)
        near = initial_measurement.copy()
        near[0] += 5  # small shift in cx
        dist_full = kf.gating_distance(mean, cov, near.reshape(1, 4), only_position=False)
        dist_pos = kf.gating_distance(mean, cov, near.reshape(1, 4), only_position=True)
        # Both should be small but potentially different
        assert dist_full[0] >= 0
        assert dist_pos[0] >= 0


# ---------------------------------------------------------------------------
# Multi-predict
# ---------------------------------------------------------------------------

class TestMultiPredict:
    def test_multi_predict_matches_sequential(self, kf):
        """Vectorised multi_predict should produce the same result as
        calling predict individually for each track."""
        rng = np.random.RandomState(42)
        n = 5
        means = rng.randn(n, 8) * 10 + np.array([300, 200, 0.5, 100, 1, 1, 0, 0])
        covs = np.stack([np.eye(8) * (10 + i) for i in range(n)])

        multi_means, multi_covs = kf.multi_predict(means, covs)

        for i in range(n):
            single_mean, single_cov = kf.predict(means[i], covs[i])
            np.testing.assert_array_almost_equal(multi_means[i], single_mean)
            np.testing.assert_array_almost_equal(multi_covs[i], single_cov)

    def test_multi_predict_output_shapes(self, kf):
        n = 3
        means = np.random.randn(n, 8)
        covs = np.stack([np.eye(8)] * n)
        pm, pc = kf.multi_predict(means, covs)
        assert pm.shape == (n, 8)
        assert pc.shape == (n, 8, 8)
