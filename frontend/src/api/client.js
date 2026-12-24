import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || ''

const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
})

// Attach appropriate auth token to every request
api.interceptors.request.use((config) => {
  // Endpoints that require the User-level token (which contains integer user_id)
  const isUserEndpoint =
    config.url === '/auth/session' ||
    config.url === '/auth/sessions' ||
    config.url?.startsWith('/auth/sessions')

  const token = isUserEndpoint
    ? localStorage.getItem('auth_token')
    : (localStorage.getItem('session_token') || localStorage.getItem('auth_token'))

  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Handle 401s globally
api.interceptors.response.use(
  (res) => res,
  (err) => {
    // Only redirect to login if unauthorized and not already on login/register
    if (
      err.response?.status === 401 &&
      !window.location.pathname.includes('/login') &&
      !window.location.pathname.includes('/register')
    ) {
      localStorage.removeItem('auth_token')
      localStorage.removeItem('session_token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export default api
export { API_BASE }
