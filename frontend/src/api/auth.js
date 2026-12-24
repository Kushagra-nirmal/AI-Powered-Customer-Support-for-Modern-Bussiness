import api from './client'

export const authAPI = {
  register: (email, password) =>
    api.post('/auth/register', { email, password }),

  login: (email, password) => {
    const formData = new URLSearchParams()
    formData.append('username', email)
    formData.append('password', password)
    formData.append('grant_type', 'password')
    return api.post('/auth/login', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
  },

  createSession: () => api.post('/auth/session'),

  getSessions: () => api.get('/auth/sessions'),

  deleteSession: (sessionId) => api.delete(`/auth/session/${sessionId}`),

  updateSessionName: (sessionId, name) => {
    const formData = new URLSearchParams()
    formData.append('name', name)
    return api.patch(`/auth/session/${sessionId}/name`, formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
  },
}
