import axios from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 60000,
})

// Get token from wherever it is stored
function getToken(): string | null {
  // Try direct token key first
  const direct = localStorage.getItem('token')
  if (direct) return direct

  // Try Zustand persisted store
  try {
    const store = localStorage.getItem('auth-store')
    if (store) {
      const parsed = JSON.parse(store)
      return parsed?.state?.token ?? null
    }
  } catch {
    return null
  }
  return null
}

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auto-logout on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('auth-store')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// ── Auth ──────────────────────────────────────────────────────────────────────

export const authApi = {
  register: (data: { email: string; username: string; password: string }) =>
    api.post('/auth/register', data),

  login: (data: { email: string; password: string }) =>
    api.post('/auth/login', data),

  me: () => api.get('/auth/me'),
}

// ── Documents ─────────────────────────────────────────────────────────────────

export const documentsApi = {
  upload: (file: File, onProgress?: (pct: number) => void) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/documents/upload', form, {
      onUploadProgress: (e) => {
        if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total))
      },
    })
  },

  list: (page = 1, limit = 20) =>
    api.get('/documents/', { params: { page, limit } }),

  get: (id: string) => api.get(`/documents/${id}`),

  delete: (id: string) => api.delete(`/documents/${id}`),

  summary: (id: string) => api.get(`/documents/${id}/summary`),

  timestamps: (id: string) => api.get(`/documents/${id}/timestamps`),

  fileUrl: (id: string) => `/api/v1/documents/${id}/file`,
}

// ── Chat ──────────────────────────────────────────────────────────────────────

export const chatApi = {
  send: (question: string, documentIds?: string[], sessionId?: string) =>
    api.post('/chat/', { question, document_ids: documentIds, session_id: sessionId }),

  sessions: () => api.get('/chat/sessions'),

  deleteSession: (id: string) => api.delete(`/chat/sessions/${id}`),
}

// ── Streaming chat via SSE ────────────────────────────────────────────────────

export function streamChat(
  question: string,
  documentIds: string[] | undefined,
  sessionId: string | undefined,
  onToken: (token: string) => void,
  onSources: (sources: any[]) => void,
  onDone: (sessionId: string) => void,
  onError: (err: string) => void,
): AbortController {
  const controller = new AbortController()
  const token = getToken()

  fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      question,
      document_ids: documentIds,
      session_id: sessionId,
    }),
    signal: controller.signal,
  }).then(async (res) => {
    if (!res.ok) {
      onError(`Error ${res.status}: ${res.statusText}`)
      return
    }

    const reader = res.body!.getReader()
    const decoder = new TextDecoder()

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      const lines = decoder.decode(value).split('\n')
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try {
          const payload = JSON.parse(line.slice(6))
          if (payload.type === 'token') onToken(payload.content)
          else if (payload.type === 'sources') onSources(payload.sources)
          else if (payload.type === 'done') onDone(payload.session_id ?? sessionId ?? '')
          else if (payload.error) onError(payload.error)
        } catch {
          // Partial chunk — ignore
        }
      }
    }
  }).catch((err) => {
    if (err.name !== 'AbortError') onError(err.message)
  })

  return controller
}

export default api