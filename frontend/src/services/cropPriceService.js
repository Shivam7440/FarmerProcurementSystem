import api from './api';

export const cropPriceService = {
  async list({ cropName, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (cropName) params.crop_name = cropName;
    const { data } = await api.get('/crop-prices/', { params });
    return data.data;
  },

  async getCurrent() {
    const { data } = await api.get('/crop-prices/current/');
    return data.data.prices;
  },

  async create(payload) {
    const { data } = await api.post('/crop-prices/', payload);
    return data.data;
  },
};
