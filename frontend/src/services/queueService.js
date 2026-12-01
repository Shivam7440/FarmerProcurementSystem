import api from './api';

export const queueService = {
  async getStatus(slotId) {
    const { data } = await api.get('/queue/status/', { params: { slot_id: slotId } });
    return data.data;
  },

  async openCheckIn(slotId) {
    const { data } = await api.post('/queue/open-checkin/', { slot_id: slotId });
    return data.data;
  },

  async callNext(slotId) {
    const { data } = await api.post('/queue/call-next/', { slot_id: slotId });
    return data.data;
  },

  async markServing(bookingId) {
    const { data } = await api.post(`/queue/${bookingId}/serve/`, {});
    return data.data;
  },

  async markNoShow(bookingId) {
    const { data } = await api.post(`/queue/${bookingId}/no-show/`, {});
    return data.data;
  },
};
