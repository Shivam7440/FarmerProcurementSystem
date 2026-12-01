import api from './api';

export const bookingService = {
  async listMine({ status, q, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (status) params.status = status;
    if (q) params.q = q;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/bookings/', { params });
    return data.data;
  },

  async get(id) {
    const { data } = await api.get(`/bookings/${id}/`);
    return data.data;
  },

  async create(slotId) {
    const { data } = await api.post('/bookings/', { slot_id: slotId });
    return data.data;
  },

  async checkIn(id) {
    const { data } = await api.post(`/bookings/${id}/check-in/`, {});
    return data.data;
  },

  async cancel(id, reason = '') {
    const { data } = await api.put(`/bookings/${id}/cancel/`, { reason });
    return data.data;
  },
};
