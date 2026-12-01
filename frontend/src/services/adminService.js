import api, { downloadCSV } from './api';

export const adminService = {
  async listUsers({ role, isActive, q, ordering, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (role) params.role = role;
    if (isActive !== undefined && isActive !== '') params.is_active = isActive;
    if (q) params.q = q;
    if (ordering) params.ordering = ordering;
    const { data } = await api.get('/auth/admin/users/', { params });
    return data.data;
  },

  async getUserDetail(userId) {
    const { data } = await api.get(`/auth/admin/users/${userId}/`);
    return data.data;
  },

  async setUserStatus(userId, isActive) {
    const { data } = await api.put(`/auth/admin/users/${userId}/status/`, { is_active: isActive });
    return data.data;
  },

  async createStaff(payload) {
    const { data } = await api.post('/auth/admin/staff/', payload);
    return data.data;
  },

  async assignStaffCentres(userId, centreIds) {
    const { data } = await api.put(`/auth/admin/staff/${userId}/centres/`, { centre_ids: centreIds });
    return data.data;
  },

  async getReport({ dateFrom, dateTo, centreId } = {}) {
    const params = {};
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (centreId) params.centre_id = centreId;
    const { data } = await api.get('/farmers/reports/', { params });
    return data.data;
  },

  async exportReportCSV({ reportType = 'centre_performance', dateFrom, dateTo, centreId } = {}) {
    const params = { report_type: reportType };
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (centreId) params.centre_id = centreId;
    return downloadCSV('/farmers/reports/export/', params, `analytics-${reportType}.csv`);
  },

  async listAuditLogs({ action, resourceType, q, dateFrom, dateTo, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (action) params.action = action;
    if (resourceType) params.resource_type = resourceType;
    if (q) params.q = q;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    const { data } = await api.get('/audit-logs/', { params });
    return data.data;
  },
};
