"""Kalman filter for bounding box state estimation in object tracking.

Implements a constant-velocity model where the state vector is:
    [cx, cy, a, h, vx, vy, va, vh]

where (cx, cy) is the bounding box centre, a is the aspect ratio (w/h),
h is the height, and (vx, vy, va, vh) are the corresponding velocities.

This formulation follows the original DeepSORT paper.
"""

import numpy as np
from typing import Tuple


class KalmanFilter:
    """Linear Kalman filter for tracking bounding boxes in image space.

    Uses a constant-velocity motion model with 8-dimensional state and
    4-dimensional measurement (cx, cy, a, h).

    The process noise scales with the state to handle objects of different
    sizes uniformly.
    """

    # Uncertainty weights for position and velocity components
    _std_weight_position = 1.0 / 20.0
    _std_weight_velocity = 1.0 / 160.0

    def __init__(self):
        ndim = 4  # measurement dimensions
        dt = 1.0  # time step (normalised to 1 frame)

        # State transition matrix F: models constant velocity
        # State = [cx, cy, a, h, vx, vy, va, vh]
        self._motion_mat = np.eye(2 * ndim, 2 * ndim)
        for i in range(ndim):
            self._motion_mat[i, ndim + i] = dt

        # Measurement matrix H: maps state to measurement
        self._update_mat = np.eye(ndim, 2 * ndim)

        self._ndim = ndim

    def initiate(
        self, measurement: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Create a new track from an unassociated measurement.

        Parameters
        ----------
        measurement : ndarray of shape (4,)
            Bounding box in (cx, cy, a, h) format.

        Returns
        -------
        mean : ndarray of shape (8,)
            Initial state mean.
        covariance : ndarray of shape (8, 8)
            Initial state covariance.
        """
        mean_pos = measurement
        mean_vel = np.zeros_like(mean_pos)
        mean = np.r_[mean_pos, mean_vel]

        # Initial covariance: large uncertainty on velocity, moderate on position
        std = [
            2 * self._std_weight_position * measurement[3],   # cx
            2 * self._std_weight_position * measurement[3],   # cy
            1e-2,                                              # a (aspect ratio)
            2 * self._std_weight_position * measurement[3],   # h
            10 * self._std_weight_velocity * measurement[3],  # vx
            10 * self._std_weight_velocity * measurement[3],  # vy
            1e-5,                                              # va
            10 * self._std_weight_velocity * measurement[3],  # vh
        ]
        covariance = np.diag(np.square(std))
        return mean, covariance

    def predict(
        self, mean: np.ndarray, covariance: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Predict the next state (prior) using the motion model.

        Parameters
        ----------
        mean : ndarray of shape (8,)
        covariance : ndarray of shape (8, 8)

        Returns
        -------
        predicted_mean : ndarray of shape (8,)
        predicted_covariance : ndarray of shape (8, 8)
        """
        # Process noise standard deviations (scaled by object height)
        std_pos = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            1e-2,
            self._std_weight_position * mean[3],
        ]
        std_vel = [
            self._std_weight_velocity * mean[3],
            self._std_weight_velocity * mean[3],
            1e-5,
            self._std_weight_velocity * mean[3],
        ]
        # Process noise covariance Q
        motion_cov = np.diag(np.square(np.r_[std_pos, std_vel]))

        # x' = F x
        predicted_mean = self._motion_mat @ mean
        # P' = F P F^T + Q
        predicted_covariance = (
            self._motion_mat @ covariance @ self._motion_mat.T + motion_cov
        )

        return predicted_mean, predicted_covariance

    def project(
        self, mean: np.ndarray, covariance: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Project the state distribution to measurement space.

        Parameters
        ----------
        mean : ndarray of shape (8,)
        covariance : ndarray of shape (8, 8)

        Returns
        -------
        projected_mean : ndarray of shape (4,)
        projected_covariance : ndarray of shape (4, 4)
        """
        # Measurement noise R
        std = [
            self._std_weight_position * mean[3],
            self._std_weight_position * mean[3],
            1e-1,
            self._std_weight_position * mean[3],
        ]
        innovation_cov = np.diag(np.square(std))

        # z = H x
        projected_mean = self._update_mat @ mean
        # S = H P H^T + R
        projected_cov = (
            self._update_mat @ covariance @ self._update_mat.T + innovation_cov
        )

        return projected_mean, projected_cov

    def update(
        self,
        mean: np.ndarray,
        covariance: np.ndarray,
        measurement: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Perform Kalman filter correction (update) step.

        Parameters
        ----------
        mean : ndarray of shape (8,)
            Predicted state mean.
        covariance : ndarray of shape (8, 8)
            Predicted state covariance.
        measurement : ndarray of shape (4,)
            Observed measurement (cx, cy, a, h).

        Returns
        -------
        updated_mean : ndarray of shape (8,)
        updated_covariance : ndarray of shape (8, 8)
        """
        projected_mean, projected_cov = self.project(mean, covariance)

        # Kalman gain K = P H^T S^{-1}
        # Solve via Cholesky for numerical stability
        chol_factor = np.linalg.cholesky(projected_cov)
        kalman_gain = np.linalg.solve(
            chol_factor,
            np.linalg.solve(chol_factor, (covariance @ self._update_mat.T).T),
        ).T

        # Innovation (residual)
        innovation = measurement - projected_mean

        # Updated state
        updated_mean = mean + kalman_gain @ innovation

        # Updated covariance: P = (I - K H) P
        identity = np.eye(len(mean))
        updated_covariance = (
            (identity - kalman_gain @ self._update_mat) @ covariance
        )

        return updated_mean, updated_covariance

    def gating_distance(
        self,
        mean: np.ndarray,
        covariance: np.ndarray,
        measurements: np.ndarray,
        only_position: bool = False,
    ) -> np.ndarray:
        """Compute Mahalanobis distance between state and measurements.

        Used for gating: only measurements within a distance threshold
        are considered for association.

        Parameters
        ----------
        mean : ndarray of shape (8,)
        covariance : ndarray of shape (8, 8)
        measurements : ndarray of shape (N, 4)
        only_position : bool
            If True, only use (cx, cy) for distance computation.

        Returns
        -------
        distances : ndarray of shape (N,)
            Squared Mahalanobis distances.
        """
        projected_mean, projected_cov = self.project(mean, covariance)

        if only_position:
            projected_mean = projected_mean[:2]
            projected_cov = projected_cov[:2, :2]
            measurements = measurements[:, :2]

        # d^2 = (z - z_hat)^T S^{-1} (z - z_hat)
        diff = measurements - projected_mean
        cholesky_factor = np.linalg.cholesky(projected_cov)
        z = np.linalg.solve(cholesky_factor, diff.T).T
        squared_maha = np.sum(z * z, axis=1)

        return squared_maha

    def multi_predict(
        self, means: np.ndarray, covariances: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Vectorised prediction for multiple tracks simultaneously.

        Parameters
        ----------
        means : ndarray of shape (N, 8)
        covariances : ndarray of shape (N, 8, 8)

        Returns
        -------
        predicted_means : ndarray of shape (N, 8)
        predicted_covariances : ndarray of shape (N, 8, 8)
        """
        n = len(means)
        predicted_means = np.zeros_like(means)
        predicted_covariances = np.zeros_like(covariances)

        for i in range(n):
            predicted_means[i], predicted_covariances[i] = self.predict(
                means[i], covariances[i]
            )

        return predicted_means, predicted_covariances
