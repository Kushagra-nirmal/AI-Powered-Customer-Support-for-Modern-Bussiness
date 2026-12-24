import api from './client'

export const ordersAPI = {
  getAll: (params) => api.get('/orders', { params }),
  getById: (id) => api.get(`/orders/${encodeURIComponent(id)}`),
  create: (data) => api.post('/orders', data),
  getTelemetry: (id) => api.get(`/orders/${encodeURIComponent(id)}/telemetry`),
  cancel: (id, reason) => api.post(`/orders/${encodeURIComponent(id)}/cancel`, { reason }),
  simulateAdvance: (id, stage) =>
    api.post(`/orders/${encodeURIComponent(id)}/simulate-advance?stage=${encodeURIComponent(stage)}`),
  setInstructions: (id, instructions) =>
    api.post(`/orders/${encodeURIComponent(id)}/instructions`, { instructions }),
}
