import api from './api';

export const notificationService = {
  async list({ unreadOnly = false, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize };
    if (unreadOnly) params.unread_only = true;
    const { data } = await api.get('/notifications/', { params });
    return data.data;
  },

  async markRead(id) {
    const { data } = await api.put(`/notifications/${id}/read/`, {});
    return data.data;
  },

  async markAllRead() {
    const { data } = await api.put('/notifications/read-all/', {});
    return data.data;
  },
};
