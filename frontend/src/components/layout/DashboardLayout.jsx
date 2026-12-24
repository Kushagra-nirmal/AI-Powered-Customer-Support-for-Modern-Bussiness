import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import {
  LayoutDashboard,
  MessageSquare,
  Ticket,
  ShoppingCart,
  LogOut,
  Bot,
  ChevronRight,
} from 'lucide-react'

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Overview', end: true },
  { to: '/chat', icon: MessageSquare, label: 'AI Chat' },
  { to: '/tickets', icon: Ticket, label: 'Tickets' },
  { to: '/orders', icon: ShoppingCart, label: 'Orders' },
]

export default function DashboardLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div style={styles.layout}>
      {/* Sidebar */}
      <aside style={styles.sidebar}>
        <div style={styles.sidebarTop}>
          <div style={styles.brand}>
            <div style={styles.brandIcon}><Bot size={20} /></div>
            <span style={styles.brandText}>SupportAI</span>
          </div>

          <nav style={styles.nav}>
            {navItems.map(({ to, icon: Icon, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                style={({ isActive }) => ({
                  ...styles.navItem,
                  ...(isActive ? styles.navItemActive : {}),
                })}
              >
                <Icon size={18} />
                <span>{label}</span>
                <ChevronRight size={14} style={{ marginLeft: 'auto', opacity: 0.35 }} />
              </NavLink>
            ))}
          </nav>
        </div>

        <div style={styles.sidebarBottom}>
          <div style={styles.userInfo}>
            <div style={styles.avatar}>
              {user?.email?.[0]?.toUpperCase() || 'U'}
            </div>
            <div style={styles.userMeta}>
              <div style={styles.userName}>{user?.email || 'User'}</div>
              <div style={styles.userRole}>Member</div>
            </div>
          </div>
          <button onClick={handleLogout} style={styles.logoutBtn} title="Sign Out">
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main style={styles.main}>
        <Outlet />
      </main>
    </div>
  )
}

const styles = {
  layout: {
    display: 'grid',
    gridTemplateColumns: '260px 1fr',
    height: '100vh',
    overflow: 'hidden',
    background: '#ffffff',
  },
  sidebar: {
    background: '#ffffff',
    borderRight: '1px solid #e2e8f0',
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'space-between',
    padding: '22px 16px',
    overflow: 'hidden',
  },
  sidebarTop: {},
  brand: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
    padding: '0 8px',
    marginBottom: 28,
  },
  brandIcon: {
    width: 36,
    height: 36,
    borderRadius: 10,
    background: 'linear-gradient(135deg, #2563eb, #4f46e5)',
    display: 'grid',
    placeItems: 'center',
    color: '#fff',
    boxShadow: '0 4px 12px rgba(37, 99, 235, 0.25)',
  },
  brandText: {
    fontSize: 18,
    fontWeight: 800,
    letterSpacing: '-0.4px',
    color: '#0f172a',
  },
  nav: {
    display: 'flex',
    flexDirection: 'column',
    gap: 4,
  },
  navItem: {
    display: 'flex',
    alignItems: 'center',
    gap: 12,
    padding: '10px 14px',
    borderRadius: 10,
    color: '#64748b',
    fontSize: 14,
    fontWeight: 500,
    textDecoration: 'none',
    transition: 'all 0.15s ease',
  },
  navItemActive: {
    background: '#eff6ff',
    color: '#2563eb',
    fontWeight: 600,
  },
  sidebarBottom: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderTop: '1px solid #f1f5f9',
    paddingTop: 16,
  },
  userInfo: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
    minWidth: 0,
  },
  avatar: {
    width: 36,
    height: 36,
    borderRadius: '50%',
    background: '#eff6ff',
    color: '#2563eb',
    fontWeight: 700,
    fontSize: 13,
    display: 'grid',
    placeItems: 'center',
    flexShrink: 0,
    border: '1px solid #bfdbfe',
  },
  userMeta: { minWidth: 0 },
  userName: {
    fontSize: 13,
    fontWeight: 600,
    color: '#0f172a',
    whiteSpace: 'nowrap',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    maxWidth: 135,
  },
  userRole: { fontSize: 11, color: '#94a3b8' },
  logoutBtn: {
    background: 'transparent',
    color: '#94a3b8',
    padding: 8,
    borderRadius: 8,
    display: 'grid',
    placeItems: 'center',
    border: 'none',
    cursor: 'pointer',
    transition: 'all 0.15s ease',
  },
  main: {
    overflow: 'auto',
    background: '#f8fafc',
  },
}
