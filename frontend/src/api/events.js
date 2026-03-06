import client from './client';

export const eventsAPI = {
  async list(params = {}) {
    const response = await client.get('/events', { params });
    return response.data;
  },

  async get(id) {
    const response = await client.get(`/events/${id}`);
    return response.data;
  },

  async acknowledge(id) {
    const response = await client.post(`/events/${id}/acknowledge`, {
      acknowledged: true,
    });
    return response.data;
  },

  async getByCamera(cameraId, params = {}) {
    const response = await client.get('/events', {
      params: { camera_id: cameraId, ...params },
    });
    return response.data;
  },

  async getUnacknowledged(params = {}) {
    const response = await client.get('/events', {
      params: { acknowledged: false, ...params },
    });
    return response.data;
  },

  async delete(id) {
    const response = await client.delete(`/events/${id}`);
    return response.data;
  },
};
