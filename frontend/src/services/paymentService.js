import api, { downloadCSV } from './api';

export const paymentService = {
  async list({ centreId, procurementId, status, paymentMethod, q, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (centreId) params.centre_id = centreId;
    if (procurementId) params.procurement_id = procurementId;
    if (status) params.status = status;
    if (paymentMethod) params.payment_method = paymentMethod;
    if (q) params.q = q;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/payments/', { params });
    return data.data;
  },

  async listMine({ status, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (status) params.status = status;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/payments/my/', { params });
    return data.data;
  },

  async get(id) {
    const { data } = await api.get(`/payments/${id}/`);
    return data.data;
  },

  async create(payload) {
    const { data } = await api.post('/payments/', payload);
    return data.data;
  },

  async exportCSV({ centreId, status, paymentMethod, q } = {}) {
    const params = {};
    if (centreId) params.centre_id = centreId;
    if (status) params.status = status;
    if (paymentMethod) params.payment_method = paymentMethod;
    if (q) params.q = q;
    return downloadCSV('/payments/export/', params, 'payments.csv');
  },
};
