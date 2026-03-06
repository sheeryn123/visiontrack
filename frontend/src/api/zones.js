import client from './client';

export const zonesAPI = {
  async list(cameraId = null) {
    const params = cameraId ? { camera_id: cameraId } : {};
    const response = await client.get('/zones', { params });
    return response.data;
  },

  async get(id) {
    const response = await client.get(`/zones/${id}`);
    return response.data;
  },

  async create(data) {
    const response = await client.post('/zones', data);
    return response.data;
  },

  async update(id, data) {
    const response = await client.put(`/zones/${id}`, data);
    return response.data;
  },

  async delete(id) {
    const response = await client.delete(`/zones/${id}`);
    return response.data;
  },

  async getCounts(zoneId) {
    const response = await client.get(`/zones/${zoneId}/counts`);
    return response.data;
  },

  async getDwellTime(zoneId) {
    const response = await client.get(`/zones/${zoneId}/dwell`);
    return response.data;
  },
};
