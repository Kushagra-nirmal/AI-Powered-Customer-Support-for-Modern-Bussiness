import { useState, useEffect, useCallback } from 'react'
import { ordersAPI } from '../api/orders'
import { useAuth } from '../context/AuthContext'
import toast from 'react-hot-toast'
import {
  ShoppingCart,
  Plus,
  Package,
  Truck,
  MapPin,
  Clock,
  Compass,
  RotateCcw,
  CheckCircle,
  AlertTriangle,
  Play,
  X,
  RefreshCw,
  ExternalLink,
} from 'lucide-react'

const STAGES = [
  'CONFIRMED',
  'PREPARING',
  'PICKED_UP',
  'OUT_FOR_DELIVERY',
  'APPROACHING',
  'DELIVERED',
  'CANCELLED',
]

export default function OrdersPage() {
  const { currentSession, createSession } = useAuth()
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedOrder, setSelectedOrder] = useState(null)
  const [telemetry, setTelemetry] = useState(null)
  const [telemetryLoading, setTelemetryLoading] = useState(false)
  const [showCreateModal, setShowCreateModal] = useState(false)

  // Order create form
  const [platform, setPlatform] = useState("Domino's")
  const [itemName, setItemName] = useState('')
  const [quantity, setQuantity] = useState(1)
  const [address, setAddress] = useState('42 MG Road, Bengaluru, Karnataka 560001')
  const [instructions, setInstructions] = useState('')
  const [creating, setCreating] = useState(false)

  // Stage advancement
  const [advancing, setAdvancing] = useState(false)

  // Load orders
  const loadOrders = useCallback(async () => {
    if (!currentSession) return
    setLoading(true)
    try {
      const { data } = await ordersAPI.getAll()
      setOrders(Array.isArray(data) ? data : [])
      if (data.length > 0 && !selectedOrder) {
        setSelectedOrder(data[0])
      }
    } catch (err) {
      toast.error('Failed to load orders')
    } finally {
      setLoading(false)
    }
  }, [currentSession, selectedOrder])

  // Ensure session exists
  useEffect(() => {
    if (!currentSession) {
      createSession()
    }
  }, [currentSession, createSession])

  useEffect(() => {
    if (currentSession) {
      loadOrders()
    }
  }, [currentSession, loadOrders])

  // Fetch telemetry whenever selected order changes
  const loadTelemetry = useCallback(async (orderId) => {
    if (!orderId) return
    setTelemetryLoading(true)
    try {
      const { data } = await ordersAPI.getTelemetry(orderId)
      setTelemetry(data)
    } catch {
      setTelemetry(null)
    } finally {
      setTelemetryLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedOrder) {
      loadTelemetry(selectedOrder.order_id)
    }
  }, [selectedOrder, loadTelemetry])

  const handleCreateOrder = async (e) => {
    e.preventDefault()
    if (!itemName.trim()) return

    setCreating(true)
    try {
      const { data } = await ordersAPI.create({
        platform,
        item_name: itemName.trim(),
        quantity: parseInt(quantity, 10) || 1,
        delivery_address: address.trim(),
        special_instructions: instructions.trim() || undefined,
      })
      toast.success(`Demo order ${data.order_id} created!`)
      setShowCreateModal(false)
      setItemName('')
      setInstructions('')
      await loadOrders()
      if (data.order) {
        setSelectedOrder(data.order)
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to place order')
    } finally {
      setCreating(false)
    }
  }

  const handleAdvanceStage = async (nextStage) => {
    if (!selectedOrder) return
    setAdvancing(true)
    try {
      const { data } = await ordersAPI.simulateAdvance(selectedOrder.order_id, nextStage)
      toast.success(`Stage advanced to ${nextStage}`)
      await loadTelemetry(selectedOrder.order_id)
    } catch (err) {
      toast.error('Failed to advance stage')
    } finally {
      setAdvancing(false)
    }
  }

  const handleCancelOrder = async () => {
    if (!selectedOrder) return
    const reason = prompt('Cancellation reason:', 'Customer changed their mind')
    if (reason === null) return

    try {
      await ordersAPI.cancel(selectedOrder.order_id, reason)
      toast.success('Order cancelled (simulated)')
      loadTelemetry(selectedOrder.order_id)
      loadOrders()
    } catch {
      toast.error('Failed to cancel order')
    }
  }

  return (
    <div style={styles.container}>
      {/* Header */}
      <div style={styles.header}>
        <div>
          <h1 style={styles.title}>Orders & Logistics</h1>
          <p style={styles.subtitle}>
            Simulated commerce orders with live GPS telemetry & stage advancement
          </p>
        </div>
        <div style={styles.headerActions}>
          <button onClick={loadOrders} className="btn btn-secondary" title="Refresh">
            <RefreshCw size={15} />
          </button>
          <button onClick={() => setShowCreateModal(true)} className="btn btn-primary">
            <Plus size={16} /> New Order
          </button>
        </div>
      </div>

      {/* Main Grid: Orders List + Live Telemetry Tracking */}
      <div style={styles.contentGrid}>
        {/* Left: Orders List */}
        <div style={styles.listContainer}>
          {loading ? (
            <div style={styles.centerLoading}>
              <Clock size={24} color="#3b82f6" />
              <p style={{ marginTop: 10, color: '#94a3b8' }}>Loading orders...</p>
            </div>
          ) : orders.length === 0 ? (
            <div style={styles.emptyState}>
              <ShoppingCart size={40} color="#94a3b8" />
              <h3 style={{ marginTop: 14, fontSize: 16, fontWeight: 700, color: '#0f172a' }}>No orders yet</h3>
              <p style={{ color: '#64748b', fontSize: 13, marginTop: 4 }}>
                Create a simulated order to test the logistics engine
              </p>
            </div>
          ) : (
            <div style={styles.ordersList}>
              {orders.map((o) => {
                const isSelected = selectedOrder?.order_id === o.order_id
                return (
                  <div
                    key={o.order_id}
                    onClick={() => setSelectedOrder(o)}
                    style={{
                      ...styles.orderCard,
                      ...(isSelected ? styles.orderCardActive : {}),
                    }}
                  >
                    <div style={styles.orderCardHeader}>
                      <span style={styles.platformBadge}>{o.platform}</span>
                      <span className="badge badge-info">{o.mode}</span>
                    </div>
                    <h3 style={styles.orderItemName}>
                      {o.quantity}x {o.item_name}
                    </h3>
                    <div style={styles.orderMeta}>
                      <span style={{ fontFamily: 'var(--font-mono)' }}>{o.order_id}</span>
                      <span style={{ marginLeft: 'auto', fontWeight: 700, color: '#0f172a' }}>
                        {o.total || '₹0'}
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Right: Live Telemetry & Tracking Console */}
        <div style={styles.trackingContainer}>
          {selectedOrder ? (
            <div style={styles.trackingContent}>
              {/* Order Banner */}
              <div style={styles.trackingBanner}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 4 }}>
                    <span style={styles.orderIdLarge}>{selectedOrder.order_id}</span>
                    <span className="badge badge-purple">{selectedOrder.platform}</span>
                    <span className="badge badge-warning">Simulated Demo</span>
                  </div>
                  <h2 style={styles.orderHeading}>
                    {selectedOrder.quantity}x {selectedOrder.item_name}
                  </h2>
                </div>

                <button onClick={handleCancelOrder} className="btn btn-danger" style={{ fontSize: 12, padding: '7px 14px' }}>
                  Cancel Order
                </button>
              </div>

              {/* Stage Stepper */}
              <div style={styles.stepperBox}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                  <span style={{ fontSize: 13, fontWeight: 700, color: '#334155' }}>
                    Simulated Courier Progress
                  </span>
                  <span style={{ fontSize: 12, color: '#2563eb', fontWeight: 600 }}>
                    Current: {telemetry?.stage || telemetry?.status || 'CONFIRMED'}
                  </span>
                </div>

                <div style={styles.stageAdvanceButtons}>
                  {STAGES.map((st) => (
                    <button
                      key={st}
                      disabled={advancing}
                      onClick={() => handleAdvanceStage(st)}
                      style={{
                        ...styles.stageAdvanceBtn,
                        ...(telemetry?.stage === st ? styles.stageAdvanceBtnActive : {}),
                      }}
                    >
                      <Play size={10} />
                      {st}
                    </button>
                  ))}
                </div>
              </div>

              {/* Courier and Live Telemetry Details */}
              <div style={styles.metaCardsGrid}>
                <div style={styles.metaCard}>
                  <div style={styles.metaCardIcon}>
                    <Truck size={18} color="#3b82f6" />
                  </div>
                  <div>
                    <span style={styles.metaCardLabel}>Assigned Courier</span>
                    <div style={styles.metaCardValue}>
                      {telemetry?.carrier_name || selectedOrder.carrier_name || 'Rider Assigned'}
                    </div>
                    <div style={styles.metaCardSub}>
                      {telemetry?.vehicle || selectedOrder.vehicle || 'EV Two-Wheeler'}
                    </div>
                  </div>
                </div>

                <div style={styles.metaCard}>
                  <div style={styles.metaCardIcon}>
                    <Clock size={18} color="#10b981" />
                  </div>
                  <div>
                    <span style={styles.metaCardLabel}>Estimated Delivery</span>
                    <div style={styles.metaCardValue}>
                      {telemetry?.eta_minutes ? `${telemetry.eta_minutes} mins` : selectedOrder.eta_desc || '25-30 mins'}
                    </div>
                    <div style={styles.metaCardSub}>
                      Speed: {telemetry?.speed_kmh ? `${telemetry.speed_kmh} km/h` : '32 km/h'}
                    </div>
                  </div>
                </div>

                <div style={styles.metaCard}>
                  <div style={styles.metaCardIcon}>
                    <MapPin size={18} color="#f59e0b" />
                  </div>
                  <div>
                    <span style={styles.metaCardLabel}>Delivery Address</span>
                    <div style={styles.metaCardValue} title={selectedOrder.delivery_address}>
                      {selectedOrder.delivery_address || 'MG Road, Bengaluru'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Raw Telemetry Coordinates & Map Mock */}
              <div style={styles.mapMockBox}>
                <div style={styles.mapHeader}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Compass size={16} color="#38bdf8" />
                    <span style={{ fontSize: 13, fontWeight: 700 }}>Live GPS Coordinates</span>
                  </div>
                  <span style={{ fontSize: 11, color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                    LAT: {telemetry?.lat || '12.9716'} | LNG: {telemetry?.lng || '77.5946'}
                  </span>
                </div>

                <div style={styles.telemetryLog}>
                  <pre style={styles.telemetryPre}>
                    {JSON.stringify(telemetry || { status: 'Awaiting telemetry tick...' }, null, 2)}
                  </pre>
                </div>
              </div>
            </div>
          ) : (
            <div style={styles.emptyDetail}>
              <Package size={48} color="#94a3b8" />
              <p style={{ marginTop: 12, color: '#64748b', fontSize: 14 }}>
                Select an order from the left to view real-time tracking
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Modal: Create Order */}
      {showCreateModal && (
        <div style={styles.modalOverlay}>
          <div style={styles.modalContent}>
            <div style={styles.modalHeader}>
              <h3 style={{ fontSize: 18, fontWeight: 700, color: '#0f172a' }}>Create Demo Order</h3>
              <button onClick={() => setShowCreateModal(false)} style={styles.closeBtn}>
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateOrder} style={styles.modalForm}>
              <div style={styles.formGroup}>
                <label style={styles.formLabel}>Merchant Platform</label>
                <select
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value)}
                  style={styles.modalSelect}
                >
                  <option value="Domino's">Domino's Pizza</option>
                  <option value="Swiggy">Swiggy Gourmet</option>
                  <option value="Amazon">Amazon Prime</option>
                  <option value="Flipkart">Flipkart Supermart</option>
                </select>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 14 }}>
                <div style={styles.formGroup}>
                  <label style={styles.formLabel}>Item Name</label>
                  <input
                    type="text"
                    value={itemName}
                    onChange={(e) => setItemName(e.target.value)}
                    placeholder="e.g. Pepperoni Feast & Garlic Bread"
                    required
                    style={styles.modalInput}
                  />
                </div>

                <div style={styles.formGroup}>
                  <label style={styles.formLabel}>Quantity</label>
                  <input
                    type="number"
                    min="1"
                    max="50"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    style={styles.modalInput}
                  />
                </div>
              </div>

              <div style={styles.formGroup}>
                <label style={styles.formLabel}>Delivery Address</label>
                <input
                  type="text"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  style={styles.modalInput}
                />
              </div>

              <div style={styles.formGroup}>
                <label style={styles.formLabel}>Rider Instructions (Optional)</label>
                <input
                  type="text"
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                  placeholder="e.g. Gate code #4012, call upon arrival"
                  style={styles.modalInput}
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
                  {creating ? 'Placing Demo Order...' : 'Place Order'}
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
  container: { padding: '28px 36px', height: '100vh', display: 'flex', flexDirection: 'column', boxSizing: 'border-box', background: '#ffffff' },
  header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 },
  title: { fontSize: 26, fontWeight: 800, letterSpacing: '-0.5px', color: '#0f172a' },
  subtitle: { fontSize: 13, color: '#64748b', marginTop: 2 },
  headerActions: { display: 'flex', gap: 10 },
  contentGrid: { display: 'grid', gridTemplateColumns: '1fr 1.5fr', gap: 20, flex: 1, minHeight: 0 },
  listContainer: {
    background: '#ffffff', border: '1px solid #e2e8f0', borderRadius: 14,
    overflowY: 'auto', display: 'flex', flexDirection: 'column',
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.02)',
  },
  ordersList: { display: 'flex', flexDirection: 'column', gap: 8, padding: 12 },
  orderCard: {
    background: '#ffffff', border: '1px solid #e2e8f0', borderRadius: 10,
    padding: '14px 16px', cursor: 'pointer', transition: 'all 0.15s ease',
  },
  orderCardActive: { borderColor: '#2563eb', background: '#eff6ff' },
  orderCardHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 },
  platformBadge: { fontSize: 12, fontWeight: 700, color: '#2563eb' },
  orderItemName: { fontSize: 14, fontWeight: 600, color: '#0f172a', marginBottom: 8 },
  orderMeta: { display: 'flex', alignItems: 'center', fontSize: 12, color: '#64748b' },
  trackingContainer: {
    background: '#ffffff', border: '1px solid #e2e8f0', borderRadius: 14,
    overflowY: 'auto', display: 'flex', flexDirection: 'column',
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.02)',
  },
  trackingContent: { padding: '24px 28px', display: 'flex', flexDirection: 'column', gap: 20 },
  trackingBanner: {
    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
    borderBottom: '1px solid #f1f5f9', paddingBottom: 16,
  },
  orderIdLarge: { fontSize: 13, fontWeight: 700, color: '#2563eb', fontFamily: 'var(--font-mono)' },
  orderHeading: { fontSize: 20, fontWeight: 800, color: '#0f172a', marginTop: 4 },
  stepperBox: {
    background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 12, padding: 16,
  },
  stageAdvanceButtons: {
    display: 'flex', flexWrap: 'wrap', gap: 8,
  },
  stageAdvanceBtn: {
    display: 'inline-flex', alignItems: 'center', gap: 6,
    padding: '6px 12px', borderRadius: 8, fontSize: 11, fontWeight: 700,
    background: '#ffffff', border: '1px solid #cbd5e1', color: '#64748b',
    cursor: 'pointer', transition: 'all 0.15s ease',
  },
  stageAdvanceBtnActive: {
    background: '#2563eb', borderColor: '#2563eb', color: '#fff',
    boxShadow: '0 2px 10px rgba(37, 99, 235, 0.25)',
  },
  metaCardsGrid: {
    display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 14,
  },
  metaCard: {
    background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 10,
    padding: 14, display: 'flex', gap: 12, alignItems: 'flex-start',
  },
  metaCardIcon: {
    width: 36, height: 36, borderRadius: 8, background: '#eff6ff',
    display: 'grid', placeItems: 'center', flexShrink: 0,
  },
  metaCardLabel: { fontSize: 11, color: '#94a3b8', textTransform: 'uppercase', fontWeight: 600 },
  metaCardValue: {
    fontSize: 13, fontWeight: 700, color: '#0f172a', marginTop: 2,
    overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 160,
  },
  metaCardSub: { fontSize: 11, color: '#64748b', marginTop: 2 },
  mapMockBox: {
    background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 12, overflow: 'hidden',
  },
  mapHeader: {
    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
    padding: '12px 16px', borderBottom: '1px solid #e2e8f0', background: '#ffffff', color: '#0f172a',
  },
  telemetryLog: { padding: 14, maxHeight: 180, overflowY: 'auto' },
  telemetryPre: {
    margin: 0, fontSize: 12, color: '#0369a1', fontFamily: 'var(--font-mono)', lineHeight: 1.5,
  },
  centerLoading: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1 },
  emptyState: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1, padding: 40 },
  emptyDetail: { display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1, padding: 40 },
  modalOverlay: {
    position: 'fixed', inset: 0, background: 'rgba(15, 23, 42, 0.45)',
    display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100, padding: 20,
    backdropFilter: 'blur(4px)',
  },
  modalContent: {
    background: '#ffffff', border: '1px solid #e2e8f0', borderRadius: 16,
    width: '100%', maxWidth: 520, padding: '28px 30px', boxShadow: '0 20px 60px rgba(0,0,0,0.12)',
  },
  modalHeader: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 },
  closeBtn: { background: 'transparent', border: 'none', color: '#94a3b8', cursor: 'pointer' },
  modalForm: { display: 'flex', flexDirection: 'column', gap: 16 },
  formGroup: { display: 'flex', flexDirection: 'column', gap: 6 },
  formLabel: { fontSize: 12, fontWeight: 600, color: '#334155' },
  modalInput: {
    background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: 8,
    padding: '10px 14px', color: '#0f172a', fontSize: 13, outline: 'none',
  },
  modalSelect: {
    background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: 8,
    padding: '10px 14px', color: '#0f172a', fontSize: 13, outline: 'none',
  },
  modalActions: { display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 10 },
}
