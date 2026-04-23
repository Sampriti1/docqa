import { create } from 'zustand'
import { persist } from 'zustand/middleware'

// ── Types ─────────────────────────────────────────────────────────────────────

export interface User {
  id: string
  email: string
  username: string
  created_at: string
}

export interface Document {
  id: string
  filename: string
  file_type: 'pdf' | 'audio' | 'video'
  status: 'processing' | 'ready' | 'error'
  created_at: string
  size_bytes: number
  summary?: string
  transcript?: string
  topics?: TimestampEntry[]
  chunk_count?: number
  duration_seconds?: number
  page_count?: number
}

export interface TimestampEntry {
  topic: string
  timestamp_seconds: number
  timestamp_formatted: string
  excerpt?: string
}

export interface ChatSource {
  doc_id: string
  chunk_text: string
  score: number
  timestamp_seconds?: number
  timestamp_formatted?: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: ChatSource[]
  timestamp: Date
  streaming?: boolean
}

// ── Auth store ────────────────────────────────────────────────────────────────

interface AuthStore {
  user: User | null
  token: string | null
  setUser: (user: User, token: string) => void
  logout: () => void
}

export const useAuthStore = create<AuthStore>()(
  persist(
    (set) => ({
      user: null,
      token: null,
      setUser: (user, token) => {
        localStorage.setItem('token', token)
        set({ user, token })
      },
      logout: () => {
        localStorage.removeItem('token')
        set({ user: null, token: null })
      },
    }),
    { name: 'auth-store' }
  )
)

// ── Document store ────────────────────────────────────────────────────────────

interface DocStore {
  documents: Document[]
  selectedDocIds: string[]
  setDocuments: (docs: Document[]) => void
  addDocument: (doc: Document) => void
  updateDocument: (id: string, patch: Partial<Document>) => void
  removeDocument: (id: string) => void
  toggleDocSelection: (id: string) => void
  clearSelection: () => void
}

export const useDocStore = create<DocStore>((set) => ({
  documents: [],
  selectedDocIds: [],
  setDocuments: (documents) => set({ documents }),
  addDocument: (doc) =>
    set((s) => ({ documents: [doc, ...s.documents] })),
  updateDocument: (id, patch) =>
    set((s) => ({
      documents: s.documents.map((d) => (d.id === id ? { ...d, ...patch } : d)),
    })),
  removeDocument: (id) =>
    set((s) => ({
      documents: s.documents.filter((d) => d.id !== id),
      selectedDocIds: s.selectedDocIds.filter((i) => i !== id),
    })),
  toggleDocSelection: (id) =>
    set((s) => ({
      selectedDocIds: s.selectedDocIds.includes(id)
        ? s.selectedDocIds.filter((i) => i !== id)
        : [...s.selectedDocIds, id],
    })),
  clearSelection: () => set({ selectedDocIds: [] }),
}))

// ── Chat store ────────────────────────────────────────────────────────────────

interface ChatStore {
  messages: ChatMessage[]
  sessionId: string | undefined
  isStreaming: boolean
  addMessage: (msg: Omit<ChatMessage, 'id' | 'timestamp'>) => string
  appendToMessage: (id: string, content: string) => void
  setMessageSources: (id: string, sources: ChatSource[]) => void
  finalizeMessage: (id: string) => void
  setSessionId: (id: string) => void
  clearChat: () => void
}

export const useChatStore = create<ChatStore>((set) => ({
  messages: [],
  sessionId: undefined,
  isStreaming: false,
  addMessage: (msg) => {
    const id = crypto.randomUUID()
    set((s) => ({
      messages: [...s.messages, { ...msg, id, timestamp: new Date() }],
      isStreaming: msg.streaming ?? false,
    }))
    return id
  },
  appendToMessage: (id, content) =>
    set((s) => ({
      messages: s.messages.map((m) =>
        m.id === id ? { ...m, content: m.content + content } : m
      ),
    })),
  setMessageSources: (id, sources) =>
    set((s) => ({
      messages: s.messages.map((m) => (m.id === id ? { ...m, sources } : m)),
    })),
  finalizeMessage: (id) =>
    set((s) => ({
      messages: s.messages.map((m) =>
        m.id === id ? { ...m, streaming: false } : m
      ),
      isStreaming: false,
    })),
  setSessionId: (sessionId) => set({ sessionId }),
  clearChat: () => set({ messages: [], sessionId: undefined, isStreaming: false }),
}))
