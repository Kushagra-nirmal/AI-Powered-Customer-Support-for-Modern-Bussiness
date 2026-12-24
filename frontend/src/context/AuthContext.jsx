import { createContext, useContext, useState, useEffect, useCallback } from 'react'
import { authAPI } from '../api/auth'
import toast from 'react-hot-toast'

const AuthContext = createContext(null)

const extractErrorMessage = (err, fallback) => {
  if (err.response?.data?.errors && Array.isArray(err.response.data.errors)) {
    return err.response.data.errors
      .map((e) => e.message?.replace(/^Value error,\s*/i, '') || e.field)
      .join('. ')
  }
  if (err.response?.data?.detail) {
    if (typeof err.response.data.detail === 'string') {
      return err.response.data.detail
    }
    if (Array.isArray(err.response.data.detail)) {
      return err.response.data.detail
        .map((d) => d.msg?.replace(/^Value error,\s*/i, '') || JSON.stringify(d))
        .join('. ')
    }
  }
  if (err.message === 'Network Error') {
    return 'Cannot connect to backend server. Make sure FastAPI is running on port 8000.'
  }
  return err.message || fallback
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('user')
    return saved ? JSON.parse(saved) : null
  })
  const [sessions, setSessions] = useState([])
  const [currentSession, setCurrentSession] = useState(null)
  const [loading, setLoading] = useState(false)

  // Create a new chat session for user
  const createSession = useCallback(async () => {
    try {
      const { data } = await authAPI.createSession()
      localStorage.setItem('session_token', data.token.access_token)
      const session = {
        id: data.session_id,
        name: data.name,
        token: data.token.access_token,
      }
      setCurrentSession(session)
      setSessions((prev) => [session, ...prev.filter((s) => s.id !== session.id)])
      return session
    } catch (err) {
      console.error('Failed to create session:', err)
      return null
    }
  }, [])

  // Load user sessions
  const loadSessions = useCallback(async () => {
    try {
      const { data } = await authAPI.getSessions()
      const mapped = data.map((s) => ({
        id: s.session_id,
        name: s.name,
        token: s.token.access_token,
      }))
      setSessions(mapped)

      if (mapped.length > 0) {
        setCurrentSession(mapped[0])
        localStorage.setItem('session_token', mapped[0].token)
      } else {
        // No session exists yet: automatically create the first session
        await createSession()
      }
      return mapped
    } catch (err) {
      console.warn('Could not load sessions:', err)
      return []
    }
  }, [createSession])

  // Login
  const login = async (email, password) => {
    setLoading(true)
    try {
      const { data } = await authAPI.login(email.trim(), password)
      const userData = { email: email.trim(), token: data.access_token }
      localStorage.setItem('auth_token', data.access_token)
      localStorage.setItem('user', JSON.stringify(userData))
      setUser(userData)
      toast.success('Logged in successfully')

      // Auto-load or create session immediately
      await loadSessions()
      return true
    } catch (err) {
      const msg = extractErrorMessage(err, 'Login failed')
      toast.error(msg, { duration: 4500 })
      return false
    } finally {
      setLoading(false)
    }
  }

  // Register
  const register = async (email, password) => {
    setLoading(true)
    try {
      const { data } = await authAPI.register(email.trim(), password)
      const userData = { email: data.email, id: data.id, token: data.token.access_token }
      localStorage.setItem('auth_token', data.token.access_token)
      localStorage.setItem('user', JSON.stringify(userData))
      setUser(userData)
      toast.success('Account created successfully')

      // Create an initial chat session for the new user
      await createSession()
      return true
    } catch (err) {
      const msg = extractErrorMessage(err, 'Registration failed')
      toast.error(msg, { duration: 5500 })
      return false
    } finally {
      setLoading(false)
    }
  }

  // Logout
  const logout = () => {
    localStorage.removeItem('auth_token')
    localStorage.removeItem('session_token')
    localStorage.removeItem('user')
    setUser(null)
    setCurrentSession(null)
    setSessions([])
    toast.success('Logged out')
  }

  // Switch session
  const switchSession = (session) => {
    localStorage.setItem('session_token', session.token)
    setCurrentSession(session)
  }

  // Auto-load sessions when authenticated
  useEffect(() => {
    if (user && !currentSession) {
      loadSessions()
    }
  }, [user, currentSession, loadSessions])

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        sessions,
        currentSession,
        login,
        register,
        logout,
        createSession,
        loadSessions,
        switchSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
