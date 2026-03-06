import client from './client';

export const authAPI = {
  async login(email, password) {
    const response = await client.post('/auth/login', { email, password });
    return response.data;
  },

  async register(data) {
    const response = await client.post('/auth/register', data);
    return response.data;
  },

  async refresh(refreshToken) {
    const response = await client.post('/auth/refresh', {
      refresh_token: refreshToken,
    });
    return response.data;
  },

  async getProfile() {
    const response = await client.get('/auth/me');
    return response.data;
  },

  async updateProfile(data) {
    const response = await client.put('/auth/me', data);
    return response.data;
  },

  async changePassword(currentPassword, newPassword) {
    const response = await client.post('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
    return response.data;
  },
};
