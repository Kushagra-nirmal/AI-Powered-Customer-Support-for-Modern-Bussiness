import api from './client'

export const ticketsAPI = {
  getAll: (params) => api.get('/tickets', { params }),
  getById: (id) => api.get(`/tickets/${encodeURIComponent(id)}`),
  create: (data) => api.post('/tickets', data),
  update: (id, data) => api.patch(`/tickets/${encodeURIComponent(id)}`, data),
  approve: (id) => api.post(`/tickets/${encodeURIComponent(id)}/approve`),
  reject: (id) => api.post(`/tickets/${encodeURIComponent(id)}/reject`),
  getKnowledgeDocs: () => api.get('/tickets/knowledge/documents'),
}
