import { useState, useEffect, useCallback } from 'react'
import { ticketsAPI } from '../api/tickets'
import toast from 'react-hot-toast'
import {
  Ticket,
  Plus,
  Search,
  CheckCircle2,
  XCircle,
  Clock,
  RefreshCw,
  UserCheck,
  Send,
  X,
} from 'lucide-react'

export default function TicketsPage() {
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [statusFilter, setStatusFilter] = useState('All')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedTicket, setSelectedTicket] = useState(null)
  const [showCreateModal, setShowCreateModal] = useState(false)

  // Form states for create
  const [newSubject, setNewSubject] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [newCategory, setNewCategory] = useState('General Support')
  const [newPriority, setNewPriority] = useState('Medium')
  const [creating, setCreating] = useState(false)

  // Form states for update note
  const [newNote, setNewNote] = useState('')
  const [updating, setUpdating] = useState(false)

  const loadTickets = useCallback(async () => {
    setLoading(true)
    try {
      const params = {}
      if (statusFilter !== 'All') params.status = statusFilter
      const { data } = await ticketsAPI.getAll(params)
      setTickets(Array.isArray(data) ? data : [])
    } catch {
      toast.error('Failed to load tickets')
    } finally {
      setLoading(false)
    }
  }, [statusFilter])

  useEffect(() => {
    loadTickets()
  }, [loadTickets])

  const handleCreateTicket = async (e) => {
    e.preventDefault()
    if (!newSubject.trim() || !newDesc.trim()) return

    setCreating(true)
    try {
      const { data } = await ticketsAPI.create({
        subject: newSubject.trim(),
        description: newDesc.trim(),
        category: newCategory,
        priority: newPriority,
      })
      toast.success(`Ticket ${data.ticket_id} created!`)
      setShowCreateModal(false)
      setNewSubject('')
      setNewDesc('')
      loadTickets()
      setSelectedTicket(data)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to create ticket')
    } finally {
      setCreating(false)
    }
  }

  const handleStatusChange = async (ticketId, newStatus) => {
    try {
      const { data } = await ticketsAPI.update(ticketId, { status: newStatus })
      toast.success(`Status updated to ${newStatus}`)
      setSelectedTicket(data)
      setTickets((prev) => prev.map((t) => (t.ticket_id === data.ticket_id ? data : t)))
    } catch {
      toast.error('Failed to update status')
    }
  }

  const handleApprove = async (ticketId) => {
    try {
      const { data } = await ticketsAPI.approve(ticketId)
      toast.success(`Ticket ${ticketId} approved!`)
      setSelectedTicket(data)
      setTickets((prev) => prev.map((t) => (t.ticket_id === data.ticket_id ? data : t)))
    } catch {
      toast.error('Failed to approve ticket')
    }
  }

  const handleReject = async (ticketId) => {
    try {
      const { data } = await ticketsAPI.reject(ticketId)
      toast.success(`Ticket ${ticketId} rejected`)
      setSelectedTicket(data)
      setTickets((prev) => prev.map((t) => (t.ticket_id === data.ticket_id ? data : t)))
    } catch {
      toast.error('Failed to reject ticket')
    }
  }

  const handleAddNote = async (e) => {
    e.preventDefault()
    if (!newNote.trim() || !selectedTicket) return

    setUpdating(true)
    try {
      const { data } = await ticketsAPI.update(selectedTicket.ticket_id, {
        internal_notes: newNote.trim(),
      })
      toast.success('Note added')
      setSelectedTicket(data)
      setTickets((prev) => prev.map((t) => (t.ticket_id === data.ticket_id ? data : t)))
      setNewNote('')
    } catch {
      toast.error('Failed to add note')
    } finally {
      setUpdating(false)
    }
  }

  const filteredTickets = tickets.filter((t) => {
    if (!searchQuery) return true
    const q = searchQuery.toLowerCase()
    return (
      t.ticket_id?.toLowerCase().includes(q) ||
      t.subject?.toLowerCase().includes(q) ||
      t.description?.toLowerCase().includes(q) ||
      t.customer_email?.toLowerCase().includes(q)
    )
  })

  const getPriorityBadge = (p) => {
    switch (p?.toLowerCase()) {
      case 'critical':
      case 'high':
        return <span className="badge badge-danger">{p}</span>
      case 'medium':
        return <span className="badge badge-warning">{p}</span>
      default:
        return <span className="badge badge-info">{p || 'Low'}</span>
    }
  }

  const getStatusBadge = (s) => {
    switch (s?.toLowerCase()) {
      case 'resolved':
      case 'closed':
        return <span className="badge badge-success">{s}</span>
      case 'in progress':
        return <span className="badge badge-purple">{s}</span>
      case 'pending approval':
        return <span className="badge badge-warning">{s}</span>
      default:
        return <span className="badge badge-info">{s || 'Open'}</span>
    }
  }

  return (
    <div style={styles.container}>
      {/* Header */}
      <div style={styles.header}>
        <div>
          <h1 style={styles.title}>Support Tickets</h1>
          <p style={styles.subtitle}>
            Track inquiries, customer escalations, and approval workflows
          </p>
        </div>
        <div style={styles.headerActions}>
          <button onClick={loadTickets} className="btn btn-secondary" title="Refresh">
            <RefreshCw size={15} />
          </button>
          <button onClick={() => setShowCreateModal(true)} className="btn btn-primary">
            <Plus size={16} /> New Ticket
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div style={styles.filterBar}>
        <div style={styles.searchBox}>
          <Search size={16} color="#94a3b8" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search tickets by ID, subject, email..."
            style={styles.searchInput}
          />
        </div>

        <div style={styles.filterPills}>
          {['All', 'Open', 'In Progress', 'Pending Approval', 'Resolved'].map((status) => (
            <button
              key={status}
              onClick={() => setStatusFilter(status)}
              style={{
                ...styles.filterPill,
                ...(statusFilter === status ? styles.filterPillActive : {}),
              }}
            >
              {status}
            </button>
          ))}
        </div>
      </div>

      {/* Content Grid */}
      <div style={styles.contentGrid}>
        {/* Ticket List */}
        <div style={styles.listContainer}>
          {loading ? (
            <div style={styles.centerLoading}>
              <Clock size={24} color="#2563eb" />
              <p style={{ marginTop: 10, color: '#64748b' }}>Loading tickets...</p>
            </div>
          ) : filteredTickets.length === 0 ? (
            <div style={styles.emptyState}>
              <Ticket size={38} color="#94a3b8" />
              <h3 style={{ marginTop: 14, fontSize: 16, fontWeight: 700, color: '#0f172a' }}>
                No tickets found
              </h3>
              <p style={{ color: '#64748b', fontSize: 13, marginTop: 4 }}>
                {searchQuery ? 'Try adjusting your search query' : 'Create a new ticket to get started'}
              </p>
            </div>
          ) : (
            <div style={styles.ticketList}>
              {filteredTickets.map((t) => {
                const isSelected = selectedTicket?.ticket_id === t.ticket_id
                return (
                  <div
                    key={t.ticket_id}
                    onClick={() => setSelectedTicket(t)}
                    style={{
                      ...styles.ticketCard,
                      ...(isSelected ? styles.ticketCardActive : {}),
                    }}
                  >
                    <div style={styles.ticketCardHeader}>
                      <span style={styles.ticketId}>{t.ticket_id}</span>
                      <div style={{ display: 'flex', gap: 6 }}>
                        {getPriorityBadge(t.priority)}
                        {getStatusBadge(t.status)}
                      </div>
                    </div>
                    <h3 style={styles.ticketSubject}>{t.subject}</h3>
                    <p style={styles.ticketSnippet}>{t.description}</p>
                    <div style={styles.ticketMeta}>
                      <span>{t.category || 'General'}</span>
                      <span>•</span>
                      <span>{t.customer_email || 'Customer'}</span>
                      <span style={{ marginLeft: 'auto' }}>
                        {new Date(t.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Selected Ticket Detail View */}
        <div style={styles.detailContainer}>
          {selectedTicket ? (
            <div style={styles.detailContent}>
              <div style={styles.detailHeader}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                    <span style={styles.ticketIdLarge}>{selectedTicket.ticket_id}</span>
                    {getPriorityBadge(selectedTicket.priority)}
                    {getStatusBadge(selectedTicket.status)}
                  </div>
                  <h2 style={styles.detailTitle}>{selectedTicket.subject}</h2>
                </div>
              </div>

              {/* Status and Action Buttons */}
              <div style={styles.actionsBar}>
                <div style={styles.statusButtonGroup}>
                  <span style={{ fontSize: 12, color: '#64748b', fontWeight: 600 }}>Status:</span>
                  {['Open', 'In Progress', 'Resolved'].map((st) => (
                    <button
                      key={st}
                      onClick={() => handleStatusChange(selectedTicket.ticket_id, st)}
                      style={{
                        ...styles.statusBtn,
                        ...(selectedTicket.status === st ? styles.statusBtnActive : {}),
                      }}
                    >
                      {st}
                    </button>
                  ))}
                </div>

                {selectedTicket.status === 'Pending Approval' && (
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button
                      onClick={() => handleApprove(selectedTicket.ticket_id)}
                      className="btn"
                      style={{ background: '#059669', color: '#fff', padding: '6px 14px', fontSize: 12 }}
                    >
                      <CheckCircle2 size={14} /> Approve
                    </button>
                    <button
                      onClick={() => handleReject(selectedTicket.ticket_id)}
                      className="btn"
                      style={{ background: '#dc2626', color: '#fff', padding: '6px 14px', fontSize: 12 }}
                    >
                      <XCircle size={14} /> Reject
                    </button>
                  </div>
                )}
              </div>

              {/* Meta Grid */}
              <div style={styles.detailMetaGrid}>
                <div style={styles.metaItem}>
                  <span style={styles.metaLabel}>Assigned Agent</span>
                  <span style={styles.metaValue}>
                    <UserCheck size={14} color="#2563eb" />
                    {selectedTicket.assigned_agent || 'AI Specialist'}
                  </span>
                </div>
                <div style={styles.metaItem}>
                  <span style={styles.metaLabel}>Customer Email</span>
                  <span style={styles.metaValue}>{selectedTicket.customer_email || 'Not provided'}</span>
                </div>
                <div style={styles.metaItem}>
                  <span style={styles.metaLabel}>Category</span>
                  <span style={styles.metaValue}>{selectedTicket.category || 'General Support'}</span>
                </div>
                <div style={styles.metaItem}>
                  <span style={styles.metaLabel}>Created At</span>
                  <span style={styles.metaValue}>
                    {new Date(selectedTicket.created_at).toLocaleString()}
                  </span>
                </div>
              </div>

              {/* Description */}
              <div style={styles.sectionBlock}>
                <h4 style={styles.sectionHeading}>Description</h4>
                <div style={styles.descriptionBox}>{selectedTicket.description}</div>
              </div>

              {/* Notes / Audit Log */}
              <div style={styles.sectionBlock}>
                <h4 style={styles.sectionHeading}>Internal Notes & History</h4>
                <div style={styles.notesBox}>
                  {selectedTicket.internal_notes ? (
                    <pre style={styles.notesPre}>{selectedTicket.internal_notes}</pre>
                  ) : (
                    <p style={{ color: '#94a3b8', fontSize: 13, fontStyle: 'italic', margin: 0 }}>
                      No internal notes recorded yet.
                    </p>
                  )}
                </div>

                <form onSubmit={handleAddNote} style={styles.noteForm}>
                  <input
                    type="text"
                    value={newNote}
                    onChange={(e) => setNewNote(e.target.value)}
                    placeholder="Append an internal update or resolution note..."
                    style={styles.noteInput}
                  />
                  <button
                    type="submit"
                    disabled={updating || !newNote.trim()}
                    className="btn btn-primary"
                    style={{ padding: '8px 16px', fontSize: 13 }}
                  >
                    <Send size={14} /> Add Note
                  </button>
                </form>
              </div>
            </div>
          ) : (
            <div style={styles.emptyDetail}>
              <Ticket size={44} color="#cbd5e1" />
              <p style={{ marginTop: 12, color: '#64748b', fontSize: 14 }}>
                Select a ticket from the list to view full details and perform actions
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Modal: Create Ticket */}
      {showCreateModal && (
        <div style={styles.modalOverlay}>
          <div style={styles.modalContent}>
            <div style={styles.modalHeader}>
              <h3 style={{ fontSize: 18, fontWeight: 700, color: '#0f172a' }}>Create Support Ticket</h3>
              <button onClick={() => setShowCreateModal(false)} style={styles.closeBtn}>
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateTicket} style={styles.modalForm}>
              <div style={styles.formGroup}>
                <label style={styles.formLabel}>Subject</label>
                <input
                  type="text"
                  value={newSubject}
                  onChange={(e) => setNewSubject(e.target.value)}
                  placeholder="Summary of customer issue or request"
                  required
                  style={styles.modalInput}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
                <div style={styles.formGroup}>
                  <label style={styles.formLabel}>Category</label>
                  <select
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value)}
                    style={styles.modalSelect}
                  >
                    <option value="General Support">General Support</option>
                    <option value="Order Issue">Order Issue</option>
                    <option value="Billing & Refund">Billing & Refund</option>
                    <option value="Technical Support">Technical Support</option>
                    <option value="Multilingual Escalation">Multilingual Escalation</option>
                  </select>
                </div>

                <div style={styles.formGroup}>
                  <label style={styles.formLabel}>Priority</label>
                  <select
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value)}
                    style={styles.modalSelect}
                  >
                    <option value="Low">Low</option>
                    <option value="Medium">Medium</option>
                    <option value="High">High</option>
                    <option value="Critical">Critical</option>
                  </select>
                </div>
              </div>

              <div style={styles.formGroup}>
                <label style={styles.formLabel}>Description</label>
                <textarea
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Describe the issue in detail..."
                  rows={4}
                  required
                  style={styles.modalTextarea}
                />
              </div>

              <div style={styles.modalActions}>
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="btn btn-secondary"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="btn btn-primary"
                >
                  {creating ? 'Creating...' : 'Create Ticket'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

const styles = {
  container: {
    padding: '30px 40px',
    height: '100vh',
    display: 'flex',
    flexDirection: 'column',
    boxSizing: 'border-box',
    background: '#f8fafc',
  },
  header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 },
  title: { fontSize: 26, fontWeight: 800, letterSpacing: '-0.5px', color: '#0f172a' },
  subtitle: { fontSize: 13, color: '#64748b', marginTop: 2 },
  headerActions: { display: 'flex', gap: 10 },
  filterBar: { display: 'flex', gap: 14, alignItems: 'center', marginBottom: 20, flexWrap: 'wrap' },
  searchBox: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    borderRadius: 10,
    padding: '0 14px',
    flex: 1,
    minWidth: 260,
    boxShadow: '0 1px 3px rgba(0,0,0,0.02)',
  },
  searchInput: {
    background: 'transparent',
    border: 'none',
    color: '#0f172a',
    fontSize: 13,
    padding: '10px 0',
    outline: 'none',
    width: '100%',
  },
  filterPills: { display: 'flex', gap: 6, flexWrap: 'wrap' },
  filterPill: {
    padding: '7px 14px',
    borderRadius: 8,
    fontSize: 12,
    fontWeight: 600,
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    color: '#64748b',
    cursor: 'pointer',
    transition: 'all 0.15s ease',
  },
  filterPillActive: { background: '#eff6ff', borderColor: '#bfdbfe', color: '#2563eb' },
  contentGrid: { display: 'grid', gridTemplateColumns: '1fr 1.35fr', gap: 20, flex: 1, minHeight: 0 },
  listContainer: {
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 14,
    overflowY: 'auto',
    display: 'flex',
    flexDirection: 'column',
    boxShadow: '0 1px 4px rgba(0,0,0,0.03)',
  },
  ticketList: { display: 'flex', flexDirection: 'column', gap: 8, padding: 12 },
  ticketCard: {
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 10,
    padding: '14px 16px',
    cursor: 'pointer',
    transition: 'all 0.15s ease',
  },
  ticketCardActive: { borderColor: '#2563eb', background: '#eff6ff' },
  ticketCardHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 },
  ticketId: { fontSize: 11, fontWeight: 700, color: '#2563eb', fontFamily: 'var(--font-mono)' },
  ticketSubject: { fontSize: 14, fontWeight: 600, color: '#0f172a', marginBottom: 4 },
  ticketSnippet: {
    fontSize: 12,
    color: '#64748b',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
    marginBottom: 10,
  },
  ticketMeta: { display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: '#94a3b8' },
  detailContainer: {
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 14,
    overflowY: 'auto',
    display: 'flex',
    flexDirection: 'column',
    boxShadow: '0 1px 4px rgba(0,0,0,0.03)',
  },
  detailContent: { padding: '26px 30px', display: 'flex', flexDirection: 'column', gap: 20 },
  detailHeader: { borderBottom: '1px solid #f1f5f9', paddingBottom: 16 },
  ticketIdLarge: { fontSize: 13, fontWeight: 700, color: '#2563eb', fontFamily: 'var(--font-mono)' },
  detailTitle: { fontSize: 20, fontWeight: 800, color: '#0f172a', marginTop: 4 },
  actionsBar: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    background: '#f8fafc',
    border: '1px solid #e2e8f0',
    borderRadius: 10,
    padding: '10px 14px',
    flexWrap: 'wrap',
    gap: 10,
  },
  statusButtonGroup: { display: 'flex', alignItems: 'center', gap: 8 },
  statusBtn: {
    padding: '5px 12px',
    borderRadius: 6,
    fontSize: 12,
    fontWeight: 600,
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    color: '#64748b',
    cursor: 'pointer',
  },
  statusBtnActive: { background: '#2563eb', color: '#fff', borderColor: '#2563eb' },
  detailMetaGrid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
    gap: 12,
    background: '#f8fafc',
    border: '1px solid #e2e8f0',
    padding: 14,
    borderRadius: 10,
  },
  metaItem: { display: 'flex', flexDirection: 'column', gap: 4 },
  metaLabel: { fontSize: 11, color: '#94a3b8', textTransform: 'uppercase', fontWeight: 600 },
  metaValue: { fontSize: 13, color: '#0f172a', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 },
  sectionBlock: { display: 'flex', flexDirection: 'column', gap: 8 },
  sectionHeading: { fontSize: 14, fontWeight: 700, color: '#0f172a' },
  descriptionBox: {
    background: '#f8fafc',
    border: '1px solid #e2e8f0',
    borderRadius: 8,
    padding: 14,
    fontSize: 13,
    lineHeight: 1.6,
    color: '#334155',
    whiteSpace: 'pre-wrap',
  },
  notesBox: {
    background: '#f8fafc',
    border: '1px solid #e2e8f0',
    borderRadius: 8,
    padding: 12,
    maxHeight: 180,
    overflowY: 'auto',
  },
  notesPre: { fontSize: 12, color: '#334155', fontFamily: 'var(--font-mono)', margin: 0, whiteSpace: 'pre-wrap' },
  noteForm: { display: 'flex', gap: 10, marginTop: 8 },
  noteInput: {
    flex: 1,
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    padding: '8px 12px',
    color: '#0f172a',
    fontSize: 13,
    outline: 'none',
  },
  emptyState: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1, padding: 40 },
  emptyDetail: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1, padding: 40 },
  centerLoading: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1 },
  modalOverlay: {
    position: 'fixed',
    inset: 0,
    background: 'rgba(15, 23, 42, 0.45)',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    zIndex: 100,
    padding: 20,
    backdropFilter: 'blur(4px)',
  },
  modalContent: {
    background: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: 16,
    width: '100%',
    maxWidth: 520,
    padding: '28px 30px',
    boxShadow: '0 20px 60px rgba(0,0,0,0.12)',
  },
  modalHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 },
  closeBtn: { background: 'transparent', border: 'none', color: '#94a3b8', cursor: 'pointer' },
  modalForm: { display: 'flex', flexDirection: 'column', gap: 16 },
  formGroup: { display: 'flex', flexDirection: 'column', gap: 6 },
  formLabel: { fontSize: 12, fontWeight: 600, color: '#334155' },
  modalInput: {
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    padding: '10px 14px',
    color: '#0f172a',
    fontSize: 13,
    outline: 'none',
  },
  modalSelect: {
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    padding: '10px 14px',
    color: '#0f172a',
    fontSize: 13,
    outline: 'none',
  },
  modalTextarea: {
    background: '#ffffff',
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    padding: '10px 14px',
    color: '#0f172a',
    fontSize: 13,
    outline: 'none',
    resize: 'vertical',
  },
  modalActions: { display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 10 },
}
