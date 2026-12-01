import api, { downloadCSV } from './api';

export const procurementService = {
  async list({ centreId, farmerId, paymentStatus, cropName, dateFrom, dateTo, q, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (centreId) params.centre_id = centreId;
    if (farmerId) params.farmer_id = farmerId;
    if (paymentStatus) params.payment_status = paymentStatus;
    if (cropName) params.crop_name = cropName;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (q) params.q = q;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/procurement/', { params });
    return data.data;
  },

  async get(id) {
    const { data } = await api.get(`/procurement/${id}/`);
    return data.data;
  },

  async getByBooking(bookingId) {
    const { data } = await api.get(`/procurement/by-booking/${bookingId}/`);
    return data.data.procurement;
  },

  async getReceipt(id) {
    const { data } = await api.get(`/procurement/${id}/receipt/`);
    return data.data;
  },

  async create(payload) {
    const { data } = await api.post('/procurement/', payload);
    return data.data;
  },

  async exportCSV({ centreId, farmerId, paymentStatus, cropName, dateFrom, dateTo, q } = {}) {
    const params = {};
    if (centreId) params.centre_id = centreId;
    if (farmerId) params.farmer_id = farmerId;
    if (paymentStatus) params.payment_status = paymentStatus;
    if (cropName) params.crop_name = cropName;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (q) params.q = q;
    return downloadCSV('/procurement/export/', params, 'procurements.csv');
  },
};
