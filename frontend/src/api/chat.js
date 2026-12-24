import api, { API_BASE } from './client'

export const chatAPI = {
  sendMessage: (messages, language = 'en', model = null) =>
    api.post('/chatbot/chat', { messages, language, model }),

  getMessages: () => api.get('/chatbot/messages'),

  clearMessages: () => api.delete('/chatbot/messages'),

  streamMessage: async function* (messages, language = 'en') {
    const token = localStorage.getItem('session_token') || localStorage.getItem('auth_token')
    const response = await fetch(`${API_BASE}/api/v1/chatbot/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ messages, language }),
    })

    if (!response.ok) throw new Error(`Stream failed: ${response.status}`)

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6))
            yield data
          } catch {
            // ignore non-json chunk
          }
        }
      }
    }
  },

  escalateToHuman: (message, language = 'en', reason = '') =>
    api.post('/chatbot/escalate-human', { message, language, reason }),

  tts: (text, voice = 'en-GB-RyanNeural') =>
    api.post('/chatbot/tts', { text, voice }, { responseType: 'blob' }),
}
