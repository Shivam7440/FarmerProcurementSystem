import api from './api';

export const authService = {
  async register(payload) {
    const { data } = await api.post('/auth/register/', payload);
    return data.data;
  },

  async login(credentials) {
    const { data } = await api.post('/auth/login/', credentials);
    return data.data;
  },

  async staffLogin(credentials) {
    const { data } = await api.post('/auth/staff-login/', credentials);
    return data.data;
  },

  async logout(refresh) {
    const { data } = await api.post('/auth/logout/', { refresh });
    return data;
  },

  async getCurrentUser() {
    const { data } = await api.get('/auth/me/');
    return data.data;
  },

  async changePassword(payload) {
    const { data } = await api.put('/auth/change-password/', payload);
    return data;
  },
};
