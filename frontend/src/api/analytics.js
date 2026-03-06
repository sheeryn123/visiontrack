import client from './client';

export const analyticsAPI = {
  async getDashboard(cameraId, period = '24h') {
    const response = await client.get('/analytics/dashboard', {
      params: { camera_id: cameraId, period },
    });
    return response.data;
  },

  async getCounting(cameraId) {
    const response = await client.get('/analytics/counting', {
      params: { camera_id: cameraId },
    });
    return response.data;
  },

  async getSpeed(cameraId) {
    const response = await client.get('/analytics/speed', {
      params: { camera_id: cameraId },
    });
    return response.data;
  },

  async getHeatmap(cameraId) {
    const response = await client.get('/analytics/heatmap', {
      params: { camera_id: cameraId },
    });
    return response.data;
  },

  async getTimeSeries(cameraId, metric, aggregation = '1h') {
    const response = await client.get('/analytics/timeseries', {
      params: { camera_id: cameraId, metric, aggregation },
    });
    return response.data;
  },

  async getObjectDistribution(cameraId, startTime, endTime) {
    const response = await client.get('/analytics/distribution', {
      params: { camera_id: cameraId, start_time: startTime, end_time: endTime },
    });
    return response.data;
  },

  async getAnomalies(cameraId, limit = 50) {
    const response = await client.get('/analytics/anomalies', {
      params: { camera_id: cameraId, limit },
    });
    return response.data;
  },

  async exportData(params) {
    const response = await client.post('/analytics/export', params, {
      responseType: 'blob',
    });
    return response.data;
  },
};
