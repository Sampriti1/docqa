import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'

// ── Mock modules ──────────────────────────────────────────────────────────────

vi.mock('../services/api', () => ({
  authApi: {
    login: vi.fn(),
    register: vi.fn(),
  },
  documentsApi: {
    list: vi.fn().mockResolvedValue({ data: { documents: [], total: 0 } }),
    upload: vi.fn(),
    delete: vi.fn(),
    summary: vi.fn(),
    timestamps: vi.fn(),
    fileUrl: (id: string) => `/api/v1/documents/${id}/file`,
  },
  chatApi: {
    send: vi.fn(),
    sessions: vi.fn().mockResolvedValue({ data: { sessions: [] } }),
  },
  streamChat: vi.fn(),
}))

// ── Store helpers ─────────────────────────────────────────────────────────────

import { useAuthStore, useDocStore, useChatStore } from '../store'

function resetStores() {
  useAuthStore.setState({ user: null, token: null })
  useDocStore.setState({ documents: [], selectedDocIds: [] })
  useChatStore.setState({ messages: [], sessionId: undefined, isStreaming: false })
}

// ── LoginPage ─────────────────────────────────────────────────────────────────

import LoginPage from '../pages/LoginPage'

describe('LoginPage', () => {
  beforeEach(resetStores)

  it('renders email and password fields', () => {
    render(<BrowserRouter><LoginPage /></BrowserRouter>)
    expect(screen.getByPlaceholderText('you@example.com')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('••••••••')).toBeInTheDocument()
  })

  it('shows error on failed login', async () => {
    const { authApi } = await import('../services/api')
    vi.mocked(authApi.login).mockRejectedValueOnce({
      response: { data: { detail: 'Invalid credentials' } }
    })

    render(<BrowserRouter><LoginPage /></BrowserRouter>)
    fireEvent.change(screen.getByPlaceholderText('you@example.com'), {
      target: { value: 'bad@example.com' }
    })
    fireEvent.change(screen.getByPlaceholderText('••••••••'), {
      target: { value: 'wrongpass' }
    })
    fireEvent.click(screen.getByText('Sign in'))

    await waitFor(() => {
      expect(screen.getByText('Invalid credentials')).toBeInTheDocument()
    })
  })

  it('redirects on successful login', async () => {
    const { authApi } = await import('../services/api')
    vi.mocked(authApi.login).mockResolvedValueOnce({
      data: {
        access_token: 'tok',
        user: { id: '1', email: 'a@b.com', username: 'user', created_at: new Date().toISOString() }
      }
    })

    render(<BrowserRouter><LoginPage /></BrowserRouter>)
    fireEvent.change(screen.getByPlaceholderText('you@example.com'), {
      target: { value: 'a@b.com' }
    })
    fireEvent.change(screen.getByPlaceholderText('••••••••'), {
      target: { value: 'password123' }
    })
    fireEvent.click(screen.getByText('Sign in'))

    await waitFor(() => {
      expect(useAuthStore.getState().token).toBe('tok')
    })
  })
})

// ── RegisterPage ──────────────────────────────────────────────────────────────

import RegisterPage from '../pages/RegisterPage'

describe('RegisterPage', () => {
  beforeEach(resetStores)

  it('renders all registration fields', () => {
    render(<BrowserRouter><RegisterPage /></BrowserRouter>)
    expect(screen.getByPlaceholderText('you@example.com')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('johndoe')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Min 8 characters')).toBeInTheDocument()
  })

  it('shows error when registration fails', async () => {
    const { authApi } = await import('../services/api')
    vi.mocked(authApi.register).mockRejectedValueOnce({
      response: { data: { detail: 'Email already registered' } }
    })

    render(<BrowserRouter><RegisterPage /></BrowserRouter>)
    fireEvent.change(screen.getByPlaceholderText('you@example.com'), {
      target: { value: 'dup@example.com' }
    })
    fireEvent.change(screen.getByPlaceholderText('johndoe'), {
      target: { value: 'user' }
    })
    fireEvent.change(screen.getByPlaceholderText('Min 8 characters'), {
      target: { value: 'password123' }
    })
    fireEvent.click(screen.getByText('Create account'))

    await waitFor(() => {
      expect(screen.getByText('Email already registered')).toBeInTheDocument()
    })
  })
})

// ── DocumentList ──────────────────────────────────────────────────────────────

import DocumentList from '../components/DocumentList'

describe('DocumentList', () => {
  beforeEach(resetStores)

  it('shows empty state when no documents', () => {
    render(<BrowserRouter><DocumentList /></BrowserRouter>)
    expect(screen.getByText(/No documents yet/)).toBeInTheDocument()
  })

  it('renders document cards', () => {
    useDocStore.setState({
      documents: [{
        id: 'doc1',
        filename: 'report.pdf',
        file_type: 'pdf',
        status: 'ready',
        created_at: new Date().toISOString(),
        size_bytes: 204800,
        chunk_count: 5,
      }],
      selectedDocIds: [],
    })

    render(<BrowserRouter><DocumentList /></BrowserRouter>)
    expect(screen.getByText('report.pdf')).toBeInTheDocument()
    expect(screen.getByText('ready')).toBeInTheDocument()
  })

  it('toggles selection when clicking a ready document', () => {
    useDocStore.setState({
      documents: [{
        id: 'doc1',
        filename: 'report.pdf',
        file_type: 'pdf',
        status: 'ready',
        created_at: new Date().toISOString(),
        size_bytes: 1024,
      }],
      selectedDocIds: [],
    })

    render(<BrowserRouter><DocumentList /></BrowserRouter>)
    fireEvent.click(screen.getByText('report.pdf'))
    expect(useDocStore.getState().selectedDocIds).toContain('doc1')
  })

  it('does not select processing documents', () => {
    useDocStore.setState({
      documents: [{
        id: 'doc2',
        filename: 'audio.mp3',
        file_type: 'audio',
        status: 'processing',
        created_at: new Date().toISOString(),
        size_bytes: 1024,
      }],
      selectedDocIds: [],
    })

    render(<BrowserRouter><DocumentList /></BrowserRouter>)
    fireEvent.click(screen.getByText('audio.mp3'))
    expect(useDocStore.getState().selectedDocIds).not.toContain('doc2')
  })
})

// ── Store unit tests ──────────────────────────────────────────────────────────

describe('ChatStore', () => {
  beforeEach(resetStores)

  it('adds a message and returns its id', () => {
    const id = useChatStore.getState().addMessage({ role: 'user', content: 'Hello' })
    expect(id).toBeTruthy()
    expect(useChatStore.getState().messages).toHaveLength(1)
  })

  it('appends to a message', () => {
    const id = useChatStore.getState().addMessage({ role: 'assistant', content: 'He', streaming: true })
    useChatStore.getState().appendToMessage(id, 'llo!')
    const msg = useChatStore.getState().messages.find(m => m.id === id)
    expect(msg?.content).toBe('Hello!')
  })

  it('clears all messages', () => {
    useChatStore.getState().addMessage({ role: 'user', content: 'Hi' })
    useChatStore.getState().clearChat()
    expect(useChatStore.getState().messages).toHaveLength(0)
  })

  it('finalizes a streaming message', () => {
    const id = useChatStore.getState().addMessage({ role: 'assistant', content: '', streaming: true })
    expect(useChatStore.getState().isStreaming).toBe(true)
    useChatStore.getState().finalizeMessage(id)
    const msg = useChatStore.getState().messages.find(m => m.id === id)
    expect(msg?.streaming).toBe(false)
    expect(useChatStore.getState().isStreaming).toBe(false)
  })
})

describe('DocStore', () => {
  beforeEach(resetStores)

  it('adds and removes documents', () => {
    const doc = { id: 'x', filename: 'f.pdf', file_type: 'pdf' as const,
                  status: 'ready' as const, created_at: '', size_bytes: 0 }
    useDocStore.getState().addDocument(doc)
    expect(useDocStore.getState().documents).toHaveLength(1)
    useDocStore.getState().removeDocument('x')
    expect(useDocStore.getState().documents).toHaveLength(0)
  })

  it('toggles document selection', () => {
    useDocStore.getState().toggleDocSelection('abc')
    expect(useDocStore.getState().selectedDocIds).toContain('abc')
    useDocStore.getState().toggleDocSelection('abc')
    expect(useDocStore.getState().selectedDocIds).not.toContain('abc')
  })

  it('clears selection', () => {
    useDocStore.getState().toggleDocSelection('a')
    useDocStore.getState().toggleDocSelection('b')
    useDocStore.getState().clearSelection()
    expect(useDocStore.getState().selectedDocIds).toHaveLength(0)
  })
})
