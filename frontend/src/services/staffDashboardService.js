import api from './api';

export const staffDashboardService = {
  async getDashboard() {
    const { data } = await api.get('/farmers/staff-dashboard/');
    return data.data;
  },

  async listFarmers({ q, district, village, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (q) params.q = q;
    if (district) params.district = district;
    if (village) params.village = village;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/farmers/directory/', { params });
    return data.data;
  },

  async getFarmerDetail(farmerId) {
    const { data } = await api.get(`/farmers/directory/${farmerId}/`);
    return data.data;
  },
};
