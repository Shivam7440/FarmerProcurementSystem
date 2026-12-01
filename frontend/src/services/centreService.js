import api from './api';

export const centreService = {
  async list({ q, isActive, district, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (q) params.q = q;
    if (isActive !== undefined && isActive !== '') params.is_active = isActive;
    if (district) params.district = district;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/centres/', { params });
    return data.data;
  },

  async listActive() {
    const { data } = await api.get('/centres/active/');
    return data.data.centres;
  },

  async get(id) {
    const { data } = await api.get(`/centres/${id}/`);
    return data.data;
  },

  async create(payload) {
    const { data } = await api.post('/centres/', payload);
    return data.data;
  },

  async update(id, payload) {
    const { data } = await api.put(`/centres/${id}/`, payload);
    return data.data;
  },

  async setStatus(id, isActive) {
    const { data } = await api.put(`/centres/${id}/status/`, { is_active: isActive });
    return data.data;
  },

  async remove(id) {
    const { data } = await api.delete(`/centres/${id}/`);
    return data;
  },
};
