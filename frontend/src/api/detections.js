import client from './client';

export const detectionsAPI = {
  async list(params = {}) {
    const response = await client.get('/detections', { params });
    return response.data;
  },

  async getByCameraId(cameraId, params = {}) {
    const response = await client.get(`/detections`, {
      params: { camera_id: cameraId, ...params },
    });
    return response.data;
  },

  async getSummary(cameraId, startTime, endTime) {
    const response = await client.get(`/detections/summary`, {
      params: { camera_id: cameraId, start_time: startTime, end_time: endTime },
    });
    return response.data;
  },

  async getByTrackId(cameraId, trackId) {
    const response = await client.get(`/detections`, {
      params: { camera_id: cameraId, track_id: trackId },
    });
    return response.data;
  },
};
