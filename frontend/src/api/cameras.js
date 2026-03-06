import client from './client';

export const camerasAPI = {
  async list(page = 1, pageSize = 50) {
    const response = await client.get('/cameras', {
      params: { page, page_size: pageSize },
    });
    return response.data;
  },

  async get(id) {
    const response = await client.get(`/cameras/${id}`);
    return response.data;
  },

  async create(data) {
    const response = await client.post('/cameras', data);
    return response.data;
  },

  async update(id, data) {
    const response = await client.put(`/cameras/${id}`, data);
    return response.data;
  },

  async delete(id) {
    const response = await client.delete(`/cameras/${id}`);
    return response.data;
  },

  async start(id) {
    const response = await client.post(`/cameras/${id}/start`);
    return response.data;
  },

  async stop(id) {
    const response = await client.post(`/cameras/${id}/stop`);
    return response.data;
  },

  async snapshot(id) {
    const response = await client.get(`/cameras/${id}/snapshot`, {
      responseType: 'blob',
    });
    return response.data;
  },
};
