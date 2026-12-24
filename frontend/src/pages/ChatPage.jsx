import { useState, useRef, useEffect, useCallback } from 'react'
import { useAuth } from '../context/AuthContext'
import { chatAPI } from '../api/chat'
import ReactMarkdown from 'react-markdown'
import toast from 'react-hot-toast'
import {
  Send,
  Bot,
  User,
  Plus,
  Trash2,
  MessageSquare,
  Loader2,
  Volume2,
  ShieldAlert,
} from 'lucide-react'

export default function ChatPage() {
  const { currentSession, sessions, createSession, switchSession } = useAuth()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [escalating, setEscalating] = useState(false)
  const [playingTTS, setPlayingTTS] = useState(false)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages, scrollToBottom])

  // Auto-create session if none exists
  useEffect(() => {
    if (!currentSession) {
      createSession()
    }
  }, [currentSession, createSession])

  // Load messages when currentSession changes
  useEffect(() => {
    if (currentSession) {
      chatAPI.getMessages()
        .then(({ data }) => {
          if (data && data.messages) {
            setMessages(data.messages)
          }
        })
        .catch(() => {})
    }
  }, [currentSession])

  const handleSend = async () => {
    const text = input.trim()
    if (!text || streaming) return

    const userMsg = { role: 'user', content: text }
    const newMessages = [...messages, userMsg]
    setMessages(newMessages)
    setInput('')
    setStreaming(true)

    // Add placeholder assistant message
    const assistantMsg = { role: 'assistant', content: '' }
    setMessages([...newMessages, assistantMsg])

    try {
      let fullContent = ''
      for await (const chunk of chatAPI.streamMessage(newMessages)) {
        if (chunk.content) {
          fullContent += chunk.content
          setMessages((prev) => {
            const updated = [...prev]
            updated[updated.length - 1] = { role: 'assistant', content: fullContent }
            return updated
          })
        }
        if (chunk.done) break
      }
    } catch {
      toast.error('Failed to get streaming response')
      setMessages((prev) => {
        const updated = [...prev]
        updated[updated.length - 1] = {
          role: 'assistant',
          content: '⚠️ Failed to connect to the AI model. Ensure the backend server is running.',
        }
        return updated
      })
    } finally {
      setStreaming(false)
      inputRef.current?.focus()
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleNewChat = async () => {
    const session = await createSession()
    if (session) {
      setMessages([])
      toast.success('New session initialized')
    }
  }

  const handleClearChat = async () => {
    try {
      await chatAPI.clearMessages()
      setMessages([])
      toast.success('Chat history cleared')
    } catch {
      toast.error('Failed to clear chat')
    }
  }

  const handleEscalateToHuman = async () => {
    const lastUserMessage =
      [...messages].reverse().find((m) => m.role === 'user')?.content ||
      'Customer requested live specialist'
    setEscalating(true)
    try {
      const { data } = await chatAPI.escalateToHuman(
        lastUserMessage,
        'en',
        'User clicked human escalation in dashboard'
      )
      toast.success(`Ticket ${data.ticket_id} created for Tier-2 support!`)
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `🚨 **Human Support Escalation Initiated**\n\nTicket **${data.ticket_id}** has been prioritized for our **${data.assigned_agent}** team. A human specialist will review this case shortly.`,
        },
      ])
    } catch {
      toast.error('Failed to escalate to human support')
    } finally {
      setEscalating(false)
    }
  }

  const handleTTS = async (text) => {
    if (playingTTS || !text) return
    setPlayingTTS(true)
    try {
      const res = await chatAPI.tts(text)
      const blob = new Blob([res.data], { type: 'audio/mpeg' })
      const url = URL.createObjectURL(blob)
      const audio = new Audio(url)
      audio.onended = () => setPlayingTTS(false)
      audio.onerror = () => setPlayingTTS(false)
      await audio.play()
    } catch {
      toast.error('Voice playback unavailable')
      setPlayingTTS(false)
    }
  }

  return (
    <div style={styles.container}>
      {/* Sessions sidebar */}
      <div style={styles.sessionsSidebar}>
        <button onClick={handleNewChat} className="btn btn-primary" style={styles.newChatBtn}>
          <Plus size={16} /> New Chat
        </button>

        <div style={styles.sessionsList}>
          {sessions.map((s) => (
            <button
              key={s.id}
              onClick={() => { switchSession(s); setMessages([]) }}
              style={{
                ...styles.sessionItem,
                ...(currentSession?.id === s.id ? styles.sessionItemActive : {}),
              }}
            >
              <MessageSquare size={14} />
              <span style={styles.sessionName}>{s.name || `Session ${s.id.slice(0, 6)}`}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Main chat area */}
      <div style={styles.chatArea}>
        {/* Top bar */}
        <div style={styles.topBar}>
          <div>
            <h2 style={styles.topTitle}>AI Support Copilot</h2>
            <p style={styles.topSubtitle}>
              Active Session: {currentSession?.name || currentSession?.id?.slice(0, 8) || 'Connecting...'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              onClick={handleEscalateToHuman}
              disabled={escalating || messages.length === 0}
              className="btn btn-secondary"
              style={{ fontSize: 12, padding: '6px 12px' }}
              title="Escalate to human agent"
            >
              <ShieldAlert size={14} color="#d97706" /> Escalate
            </button>
            <button onClick={handleClearChat} style={styles.clearBtn} title="Clear conversation">
              <Trash2 size={15} />
            </button>
          </div>
        </div>

        {/* Messages */}
        <div style={styles.messagesArea}>
          {messages.length === 0 && (
            <div style={styles.emptyState}>
              <div style={styles.emptyIconCircle}>
                <Bot size={36} color="#2563eb" />
              </div>
              <h3 style={{ fontSize: 18, fontWeight: 700, marginTop: 16, color: '#0f172a' }}>
                SupportAI Agent Swarm
              </h3>
              <p style={{ color: '#64748b', fontSize: 13, marginTop: 6, maxWidth: 380, lineHeight: 1.5 }}>
                Ask anything about orders, logistics tracking, refund requests, knowledge documents, or escalate to human specialists.
              </p>
            </div>
          )}

          {messages.map((msg, i) => (
            <div
              key={i}
              style={{
                ...styles.msgRow,
                justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start',
              }}
            >
              {msg.role === 'assistant' && (
                <div style={styles.avatarBot}>
                  <Bot size={16} />
                </div>
              )}
              <div
                style={{
                  ...styles.bubble,
                  ...(msg.role === 'user' ? styles.bubbleUser : styles.bubbleBot),
                }}
              >
                {msg.role === 'assistant' ? (
                  <>
                    <ReactMarkdown
                      components={{
                        p: ({ children }) => <p style={{ margin: '4px 0', lineHeight: 1.65 }}>{children}</p>,
                        ul: ({ children }) => <ul style={{ paddingLeft: 18, margin: '6px 0' }}>{children}</ul>,
                        ol: ({ children }) => <ol style={{ paddingLeft: 18, margin: '6px 0' }}>{children}</ol>,
                        code: ({ children }) => (
                          <code style={{ background: '#e2e8f0', padding: '2px 6px', borderRadius: 4, fontSize: 12, fontFamily: 'var(--font-mono)', color: '#0f172a' }}>
                            {children}
                          </code>
                        ),
                        pre: ({ children }) => (
                          <pre style={{ background: '#f8fafc', border: '1px solid #e2e8f0', padding: 14, borderRadius: 8, overflow: 'auto', margin: '8px 0', fontSize: 12, color: '#0f172a' }}>
                            {children}
                          </pre>
                        ),
                      }}
                    >
                      {msg.content || '...'}
                    </ReactMarkdown>

                    {msg.content && !streaming && (
                      <button
                        onClick={() => handleTTS(msg.content)}
                        style={styles.ttsBtn}
                        title="Read aloud with JARVIS voice"
                      >
                        <Volume2 size={12} />
                        <span>Voice</span>
                      </button>
                    )}
                  </>
                ) : (
                  <span>{msg.content}</span>
                )}
              </div>
              {msg.role === 'user' && (
                <div style={styles.avatarUser}>
                  <User size={16} />
                </div>
              )}
            </div>
          ))}

          {streaming && messages[messages.length - 1]?.content === '' && (
            <div style={styles.typingIndicator}>
              <Loader2 size={14} color="#2563eb" style={{ animation: 'spin 1s linear infinite' }} />
              <span>Agents reasoning...</span>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Composer */}
        <div style={styles.composer}>
          <div style={styles.composerBox}>
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a question or enter an order inquiry..."
              rows={1}
              style={styles.composerInput}
              disabled={streaming}
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || streaming}
              style={{
                ...styles.sendBtn,
                opacity: input.trim() && !streaming ? 1 : 0.4,
              }}
            >
              <Send size={16} />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

const styles = {
  container: {
    display: 'grid',
    gridTemplateColumns: '240px 1fr',
    height: '100vh',
    overflow: 'hidden',
    background: '#ffffff',
  },
  sessionsSidebar: {
    background: '#f8fafc',
    borderRight: '1px solid #e2e8f0',
    padding: '16px 14px',
    display: 'flex',
    flexDirection: 'column',
    overflow: 'hidden',
  },
  newChatBtn: {
    width: '100%',
    marginBottom: 14,
    borderRadius: 10,
    fontSize: 13,
    padding: '10px 14px',
  },
  sessionsList: {
    flex: 1,
    overflowY: 'auto',
    display: 'flex',
    flexDirection: 'column',
    gap: 3,
  },
  sessionItem: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    padding: '9px 12px',
    borderRadius: 8,
    fontSize: 13,
    color: '#64748b',
    background: 'transparent',
    border: 'none',
    cursor: 'pointer',
    textAlign: 'left',
    width: '100%',
    transition: 'all 0.15s ease',
  },
  sessionItemActive: {
    background: '#eff6ff',
    color: '#2563eb',
    fontWeight: 600,
  },
  sessionName: {
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  chatArea: {
    display: 'flex',
    flexDirection: 'column',
    height: '100vh',
    overflow: 'hidden',
    background: '#ffffff',
  },
  topBar: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: '14px 28px',
    borderBottom: '1px solid #e2e8f0',
    background: '#ffffff',
    flexShrink: 0,
  },
  topTitle: { fontSize: 16, fontWeight: 700, color: '#0f172a' },
  topSubtitle: { fontSize: 12, color: '#64748b', marginTop: 2 },
  clearBtn: {
    background: '#ffffff',
    color: '#64748b',
    border: '1px solid #e2e8f0',
    borderRadius: 8,
    padding: '6px 10px',
    display: 'grid',
    placeItems: 'center',
    cursor: 'pointer',
    boxShadow: '0 1px 2px rgba(0,0,0,0.03)',
  },
  messagesArea: {
    flex: 1,
    overflowY: 'auto',
    padding: '24px 36px',
    display: 'flex',
    flexDirection: 'column',
    gap: 18,
    background: '#ffffff',
  },
  emptyState: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    flex: 1,
    textAlign: 'center',
  },
  emptyIconCircle: {
    width: 64,
    height: 64,
    borderRadius: 16,
    background: '#eff6ff',
    border: '1px solid #bfdbfe',
    display: 'grid',
    placeItems: 'center',
  },
  msgRow: { display: 'flex', alignItems: 'flex-start', gap: 10 },
  avatarBot: {
    width: 32,
    height: 32,
    borderRadius: '50%',
    background: '#eff6ff',
    border: '1px solid #bfdbfe',
    display: 'grid',
    placeItems: 'center',
    color: '#2563eb',
    flexShrink: 0,
    marginTop: 2,
  },
  avatarUser: {
    width: 32,
    height: 32,
    borderRadius: '50%',
    background: '#f1f5f9',
    border: '1px solid #cbd5e1',
    display: 'grid',
    placeItems: 'center',
    color: '#475569',
    flexShrink: 0,
    marginTop: 2,
  },
  bubble: {
    maxWidth: '72%',
    padding: '13px 18px',
    borderRadius: 14,
    fontSize: 14,
    lineHeight: 1.6,
    wordBreak: 'break-word',
  },
  bubbleBot: {
    background: '#f8fafc',
    border: '1px solid #e2e8f0',
    borderTopLeftRadius: 4,
    color: '#0f172a',
    boxShadow: '0 1px 3px rgba(0,0,0,0.02)',
  },
  bubbleUser: {
    background: '#2563eb',
    color: '#ffffff',
    borderTopRightRadius: 4,
    boxShadow: '0 2px 8px rgba(37, 99, 235, 0.2)',
  },
  ttsBtn: {
    marginTop: 8,
    display: 'inline-flex',
    alignItems: 'center',
    gap: 4,
    background: '#eff6ff',
    border: '1px solid #bfdbfe',
    color: '#2563eb',
    padding: '3px 8px',
    borderRadius: 6,
    fontSize: 11,
    fontWeight: 600,
    cursor: 'pointer',
  },
  typingIndicator: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    color: '#64748b',
    fontSize: 13,
  },
  composer: {
    borderTop: '1px solid #e2e8f0',
    padding: '16px 28px',
    background: '#ffffff',
    flexShrink: 0,
  },
  composerBox: {
    display: 'flex',
    alignItems: 'flex-end',
    gap: 10,
    background: '#f8fafc',
    border: '1px solid #cbd5e1',
    borderRadius: 14,
    padding: '8px 12px 8px 18px',
  },
  composerInput: {
    flex: 1,
    background: 'transparent',
    border: 'none',
    color: '#0f172a',
    fontSize: 14,
    lineHeight: 1.5,
    resize: 'none',
    outline: 'none',
    minHeight: 24,
    maxHeight: 120,
    padding: '6px 0',
  },
  sendBtn: {
    width: 38,
    height: 38,
    borderRadius: 10,
    background: '#2563eb',
    color: '#ffffff',
    display: 'grid',
    placeItems: 'center',
    border: 'none',
    cursor: 'pointer',
    flexShrink: 0,
    transition: 'all 0.15s ease',
  },
}
