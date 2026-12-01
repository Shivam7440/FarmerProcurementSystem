import api from './api';

export const farmerService = {
  async getProfile() {
    const { data } = await api.get('/farmers/profile/');
    return data.data;
  },

  async updateProfile(payload) {
    const { data } = await api.put('/farmers/profile/', payload);
    return data.data;
  },

  async getDashboard() {
    const { data } = await api.get('/farmers/dashboard/');
    return data.data;
  },
};
