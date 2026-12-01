import api from './api';

export const slotService = {
  async list({ centreId, dateFrom, dateTo, status, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (centreId) params.centre_id = centreId;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (status) params.status = status;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/slots/', { params });
    return data.data;
  },

  async getAvailable(centreId, date) {
    const params = { centre_id: centreId };
    if (date) params.date = date;
    const { data } = await api.get('/slots/available/', { params });
    return data.data;
  },

  async create(payload) {
    const { data } = await api.post('/slots/', payload);
    return data.data;
  },

  async update(id, payload) {
    const { data } = await api.put(`/slots/${id}/`, payload);
    return data.data;
  },

  async setStatus(id, isActive) {
    const { data } = await api.put(`/slots/${id}/status/`, { is_active: isActive });
    return data.data;
  },

  async remove(id) {
    const { data } = await api.delete(`/slots/${id}/`);
    return data;
  },
};
