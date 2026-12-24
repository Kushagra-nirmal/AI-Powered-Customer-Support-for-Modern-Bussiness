import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { UserPlus, Mail, Lock, Bot } from 'lucide-react'
import toast from 'react-hot-toast'

export default function RegisterPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const { register, loading } = useAuth()
  const navigate = useNavigate()

  // Live password checks
  const hasMinLen = password.length >= 8 && password.length <= 64
  const hasUpper = /[A-Z]/.test(password)
  const hasLower = /[a-z]/.test(password)
  const hasNum = /[0-9]/.test(password)
  const hasSpecial = /[!@#$%^&*(),.?":{}|<>]/.test(password)
  const isPasswordValid = hasMinLen && hasUpper && hasLower && hasNum && hasSpecial

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!isPasswordValid) {
      toast.error('Please fulfill all password requirements below')
      return
    }
    if (password !== confirm) {
      toast.error('Passwords do not match')
      return
    }
    const ok = await register(email, password)
    if (ok) navigate('/')
  }

  return (
    <div style={styles.container}>
      <div style={styles.card}>
        <div style={styles.logo}>
          <div style={styles.iconCircle}>
            <Bot size={24} color="#2563eb" />
          </div>
          <div>
            <h1 style={styles.title}>SupportAI</h1>
            <p style={styles.subtitle}>Create your enterprise operations account</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} style={styles.form}>
          <div style={styles.field}>
            <label style={styles.label}>Email Address</label>
            <div style={styles.inputWrap}>
              <Mail size={16} color="#94a3b8" />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@company.com"
                required
                style={styles.input}
              />
            </div>
          </div>

          <div style={styles.field}>
            <label style={styles.label}>Password</label>
            <div style={styles.inputWrap}>
              <Lock size={16} color="#94a3b8" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Create a strong password"
                required
                style={styles.input}
              />
            </div>

            {/* Password requirements helper box */}
            <div style={styles.reqsBox}>
              <div style={styles.reqItem(hasMinLen)}>
                <span style={styles.reqDot(hasMinLen)}>{hasMinLen ? '✓' : '•'}</span>
                <span>8–64 characters</span>
              </div>
              <div style={styles.reqItem(hasUpper)}>
                <span style={styles.reqDot(hasUpper)}>{hasUpper ? '✓' : '•'}</span>
                <span>Uppercase letter (A–Z)</span>
              </div>
              <div style={styles.reqItem(hasLower)}>
                <span style={styles.reqDot(hasLower)}>{hasLower ? '✓' : '•'}</span>
                <span>Lowercase letter (a–z)</span>
              </div>
              <div style={styles.reqItem(hasNum)}>
                <span style={styles.reqDot(hasNum)}>{hasNum ? '✓' : '•'}</span>
                <span>Number (0–9)</span>
              </div>
              <div style={styles.reqItem(hasSpecial)}>
                <span style={styles.reqDot(hasSpecial)}>{hasSpecial ? '✓' : '•'}</span>
                <span>Special character (!@#$%...)</span>
              </div>
            </div>
          </div>

          <div style={styles.field}>
            <label style={styles.label}>Confirm Password</label>
            <div style={styles.inputWrap}>
              <Lock size={16} color="#94a3b8" />
              <input
                type="password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                placeholder="Re-enter password"
                required
                style={styles.input}
              />
            </div>
            {confirm && password !== confirm && (
              <span style={{ fontSize: 11, color: '#dc2626', marginTop: 2 }}>
                Passwords do not match
              </span>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn btn-primary"
            style={styles.submit}
          >
            <UserPlus size={16} />
            {loading ? 'Creating Account...' : 'Create Account'}
          </button>
        </form>

        <p style={styles.footer}>
          Already have an account?{' '}
          <Link to="/login" style={{ color: '#2563eb', fontWeight: 600 }}>
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}

const styles = {
  container: {
    minHeight: '100vh',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: '#f8fafc',
    padding: '30px 20px',
  },
  card: {
    width: '100%',
    maxWidth: 440,
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 16,
    padding: '36px 32px',
    boxShadow: '0 4px 25px rgba(0, 0, 0, 0.05)',
  },
  logo: { display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 },
  iconCircle: {
    width: 44,
    height: 44,
    borderRadius: 12,
    background: '#eff6ff',
    display: 'grid',
    placeItems: 'center',
    border: '1px solid #bfdbfe',
  },
  title: { fontSize: 22, fontWeight: 800, letterSpacing: '-0.5px', color: '#0f172a' },
  subtitle: { color: '#64748b', fontSize: 12, marginTop: 2 },
  form: { display: 'flex', flexDirection: 'column', gap: 16 },
  field: { display: 'flex', flexDirection: 'column', gap: 6 },
  label: { fontSize: 12, fontWeight: 600, color: '#334155' },
  inputWrap: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    borderRadius: 10,
    padding: '0 14px',
  },
  input: {
    flex: 1,
    background: 'transparent',
    border: 'none',
    color: '#0f172a',
    fontSize: 14,
    padding: '11px 0',
    outline: 'none',
  },
  reqsBox: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr',
    gap: '5px 12px',
    background: '#f8fafc',
    padding: '10px 12px',
    borderRadius: 8,
    marginTop: 6,
    border: '1px solid #e2e8f0',
  },
  reqItem: (ok) => ({
    display: 'flex',
    alignItems: 'center',
    gap: 6,
    fontSize: 11,
    color: ok ? '#059669' : '#94a3b8',
    fontWeight: ok ? 600 : 400,
    transition: 'color 0.15s ease',
  }),
  reqDot: (ok) => ({
    fontWeight: 800,
    fontSize: 12,
    color: ok ? '#059669' : '#94a3b8',
  }),
  submit: { width: '100%', padding: '12px 20px', marginTop: 6, fontSize: 14 },
  footer: { textAlign: 'center', marginTop: 20, fontSize: 13, color: '#64748b' },
}
