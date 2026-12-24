import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  MessageSquare,
  Ticket,
  ShoppingCart,
  Activity,
  ArrowRight,
  Zap,
  Shield,
  Brain,
} from 'lucide-react'

export default function OverviewPage() {
  const navigate = useNavigate()
  const [health, setHealth] = useState(null)

  useEffect(() => {
    fetch('/health')
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth({ status: 'unreachable' }))
  }, [])

  const cards = [
    {
      icon: MessageSquare,
      title: 'AI Chat',
      desc: 'Real-time streaming conversations with the autonomous AI copilot',
      color: '#2563eb',
      bg: '#eff6ff',
      path: '/chat',
    },
    {
      icon: Ticket,
      title: 'Tickets',
      desc: 'Review customer inquiries, approve refunds, and manage escalations',
      color: '#7c3aed',
      bg: '#f5f3ff',
      path: '/tickets',
    },
    {
      icon: ShoppingCart,
      title: 'Orders',
      desc: 'Simulate commerce orders with live GPS coordinates & telemetry',
      color: '#059669',
      bg: '#ecfdf5',
      path: '/orders',
    },
  ]

  const features = [
    { icon: Zap, label: '4-Agent Pipeline', desc: 'Planner → Retriever → Synthesizer → Critic' },
    { icon: Brain, label: 'Long-Term Memory', desc: 'Persistent customer context with pgvector' },
    { icon: Shield, label: 'Production Grade', desc: 'Rate limiting, circuit breakers & telemetry' },
    { icon: Activity, label: 'Real-Time Streaming', desc: 'SSE token streaming & live courier GPS' },
  ]

  return (
    <div style={styles.page}>
      {/* Top Header */}
      <div style={styles.header}>
        <div>
          <h1 style={styles.heading}>Dashboard</h1>
          <p style={styles.subheading}>
            Enterprise Customer Operations & Agentic Support Workspace
          </p>
        </div>
        <div style={styles.healthBadge}>
          <div
            style={{
              width: 8,
              height: 8,
              borderRadius: '50%',
              background:
                health?.status === 'healthy'
                  ? '#059669'
                  : health?.status === 'degraded'
                  ? '#d97706'
                  : '#dc2626',
            }}
          />
          <span>API: {health?.status || 'checking...'}</span>
        </div>
      </div>

      {/* Main Action Cards */}
      <div style={styles.grid}>
        {cards.map((card) => (
          <button
            key={card.title}
            onClick={() => navigate(card.path)}
            style={styles.card}
            onMouseEnter={(e) => {
              e.currentTarget.style.borderColor = card.color
              e.currentTarget.style.transform = 'translateY(-2px)'
              e.currentTarget.style.boxShadow = '0 8px 24px rgba(0, 0, 0, 0.06)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.borderColor = '#e2e8f0'
              e.currentTarget.style.transform = 'translateY(0)'
              e.currentTarget.style.boxShadow = '0 1px 4px rgba(0, 0, 0, 0.04)'
            }}
          >
            <div style={{ ...styles.cardIcon, background: card.bg, color: card.color }}>
              <card.icon size={22} />
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <h3 style={styles.cardTitle}>{card.title}</h3>
              <p style={styles.cardDesc}>{card.desc}</p>
            </div>
            <ArrowRight size={16} color="#94a3b8" />
          </button>
        ))}
      </div>

      {/* Architecture Highlights */}
      <h2 style={styles.sectionTitle}>System Architecture</h2>
      <div style={styles.featureGrid}>
        {features.map((f) => (
          <div key={f.label} style={styles.featureCard}>
            <div style={styles.featureIcon}>
              <f.icon size={18} color="#2563eb" />
            </div>
            <div>
              <div style={styles.featureLabel}>{f.label}</div>
              <div style={styles.featureDesc}>{f.desc}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

const styles = {
  page: { padding: '36px 44px', maxWidth: 1120 },
  header: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 32 },
  heading: { fontSize: 28, fontWeight: 800, letterSpacing: '-0.8px', color: '#0f172a' },
  subheading: { color: '#64748b', fontSize: 14, marginTop: 4 },
  healthBadge: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 999,
    padding: '7px 16px',
    fontSize: 12,
    fontWeight: 600,
    color: '#475569',
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.03)',
  },
  grid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 18, marginBottom: 44 },
  card: {
    display: 'flex',
    alignItems: 'center',
    gap: 16,
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 14,
    padding: '22px 24px',
    textAlign: 'left',
    cursor: 'pointer',
    transition: 'all 0.2s ease',
    width: '100%',
    boxShadow: '0 1px 4px rgba(0, 0, 0, 0.04)',
  },
  cardIcon: { width: 48, height: 48, borderRadius: 12, display: 'grid', placeItems: 'center', flexShrink: 0 },
  cardTitle: { fontSize: 16, fontWeight: 700, marginBottom: 4, color: '#0f172a' },
  cardDesc: { fontSize: 13, color: '#64748b', lineHeight: 1.45 },
  sectionTitle: { fontSize: 18, fontWeight: 700, marginBottom: 18, color: '#0f172a' },
  featureGrid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 14 },
  featureCard: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: 14,
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 12,
    padding: '18px 20px',
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.02)',
  },
  featureIcon: {
    width: 36,
    height: 36,
    borderRadius: 8,
    background: '#eff6ff',
    display: 'grid',
    placeItems: 'center',
    flexShrink: 0,
  },
  featureLabel: { fontSize: 14, fontWeight: 700, marginBottom: 2, color: '#0f172a' },
  featureDesc: { fontSize: 12, color: '#64748b', lineHeight: 1.45 },
}
