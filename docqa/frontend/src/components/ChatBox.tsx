import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, StopCircle, Trash2, Play, ExternalLink } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { useChatStore, useDocStore, ChatSource } from '../store'
import { streamChat } from '../services/api'
import { documentsApi } from '../services/api'

// ── Source chip ───────────────────────────────────────────────────────────────

function SourceChip({
  source,
  onPlay,
}: {
  source: ChatSource
  onPlay?: (src: ChatSource) => void
}) {
  const { documents } = useDocStore()
  const doc = documents.find((d) => d.id === source.doc_id)
  const filename = doc?.filename ?? source.doc_id.slice(0, 8) + '…'
  const hasTimestamp = source.timestamp_seconds != null

  return (
    <div className="inline-flex items-center gap-1.5 bg-gray-700/60 border border-gray-600
                    rounded-lg px-2.5 py-1 text-xs text-gray-300 max-w-[280px]">
      <span className="truncate" title={filename}>{filename}</span>
      {source.timestamp_formatted && (
        <span className="text-indigo-400 font-mono shrink-0">{source.timestamp_formatted}</span>
      )}
      <span className="text-gray-500 shrink-0">
        {Math.round(source.score * 100)}%
      </span>
      {hasTimestamp && onPlay && (
        <button
          onClick={() => onPlay(source)}
          className="shrink-0 text-indigo-400 hover:text-indigo-300 transition-colors"
          title="Play at timestamp"
        >
          <Play size={11} fill="currentColor" />
        </button>
      )}
    </div>
  )
}

// ── Message bubble ────────────────────────────────────────────────────────────

function MessageBubble({
  role,
  content,
  sources,
  streaming,
  onPlay,
}: {
  role: 'user' | 'assistant'
  content: string
  sources?: ChatSource[]
  streaming?: boolean
  onPlay?: (src: ChatSource) => void
}) {
  const isUser = role === 'user'

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div className={`max-w-[80%] ${isUser ? 'order-2' : 'order-1'}`}>
        {/* Bubble */}
        <div
          className={`rounded-2xl px-4 py-3 text-sm leading-relaxed
            ${isUser
              ? 'bg-indigo-600 text-white rounded-br-sm'
              : 'bg-gray-800 text-gray-100 rounded-bl-sm border border-gray-700'
            }`}
        >
          {isUser ? (
            content
          ) : (
            <ReactMarkdown
              components={{
                p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
                ul: ({ children }) => <ul className="list-disc list-inside mb-2 space-y-1">{children}</ul>,
                ol: ({ children }) => <ol className="list-decimal list-inside mb-2 space-y-1">{children}</ol>,
                code: ({ children }) => (
                  <code className="bg-gray-900 px-1 py-0.5 rounded text-xs font-mono text-indigo-300">
                    {children}
                  </code>
                ),
                strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
              }}
            >
              {content}
            </ReactMarkdown>
          )}
          {streaming && (
            <span className="inline-block w-1.5 h-4 bg-indigo-400 animate-pulse ml-0.5 align-middle" />
          )}
        </div>

        {/* Sources */}
        {sources && sources.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {sources.map((src, i) => (
              <SourceChip key={i} source={src} onPlay={onPlay} />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// ── Media player modal ────────────────────────────────────────────────────────

function MediaPlayer({
  docId,
  startSeconds,
  onClose,
}: {
  docId: string
  startSeconds: number
  onClose: () => void
}) {
  const { documents } = useDocStore()
  const doc = documents.find((d) => d.id === docId)
  const audioRef = useRef<HTMLAudioElement | HTMLVideoElement | null>(null)
  const fileUrl = documentsApi.fileUrl(docId)

  useEffect(() => {
    const el = audioRef.current
    if (el) {
      el.currentTime = startSeconds
      el.play().catch(() => {})
    }
  }, [startSeconds])

  const isVideo = doc?.file_type === 'video'

  return (
    <div
      className="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
      onClick={onClose}
    >
      <div
        className="bg-gray-900 rounded-2xl p-4 w-[90vw] max-w-lg border border-gray-700 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-3">
          <div>
            <p className="text-sm font-medium text-white">{doc?.filename}</p>
            <p className="text-xs text-gray-400">Playing from {formatTs(startSeconds)}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white">
            ✕
          </button>
        </div>

        {isVideo ? (
          <video
            ref={audioRef as any}
            src={fileUrl}
            controls
            className="w-full rounded-lg max-h-64"
          />
        ) : (
          <audio
            ref={audioRef as any}
            src={fileUrl}
            controls
            className="w-full"
          />
        )}
      </div>
    </div>
  )
}

function formatTs(s: number) {
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = Math.floor(s % 60)
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
  return `${m}:${String(sec).padStart(2, '0')}`
}

// ── Main ChatBox ──────────────────────────────────────────────────────────────

export default function ChatBox() {
  const { messages, sessionId, isStreaming, addMessage, appendToMessage,
          setMessageSources, finalizeMessage, setSessionId, clearChat } = useChatStore()
  const { selectedDocIds } = useDocStore()
  const [input, setInput] = useState('')
  const [abortController, setAbortController] = useState<AbortController | null>(null)
  const [mediaPlay, setMediaPlay] = useState<{ docId: string; startSeconds: number } | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = useCallback(async () => {
    if (!input.trim() || isStreaming) return
    const question = input.trim()
    setInput('')

    // Add user message
    addMessage({ role: 'user', content: question })

    // Placeholder assistant message
    const assistantId = addMessage({ role: 'assistant', content: '', streaming: true })

    const ctrl = streamChat(
      question,
      selectedDocIds.length > 0 ? selectedDocIds : undefined,
      sessionId,
      (token) => appendToMessage(assistantId, token),
      (sources) => setMessageSources(assistantId, sources),
      (sid) => { setSessionId(sid); finalizeMessage(assistantId) },
      (err) => {
        appendToMessage(assistantId, `\n\n*Error: ${err}*`)
        finalizeMessage(assistantId)
      },
    )
    setAbortController(ctrl)
  }, [input, isStreaming, selectedDocIds, sessionId])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleStop = () => {
    abortController?.abort()
    setAbortController(null)
  }

  const handlePlay = (src: ChatSource) => {
    if (src.timestamp_seconds != null) {
      setMediaPlay({ docId: src.doc_id, startSeconds: src.timestamp_seconds })
    }
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-800">
        <div>
          <h2 className="text-sm font-semibold text-white">Chat</h2>
          {selectedDocIds.length > 0 ? (
            <p className="text-xs text-indigo-400">
              Searching {selectedDocIds.length} selected document{selectedDocIds.length > 1 ? 's' : ''}
            </p>
          ) : (
            <p className="text-xs text-gray-500">Searching all documents</p>
          )}
        </div>
        <button
          onClick={clearChat}
          className="p-1.5 rounded-lg hover:bg-gray-800 text-gray-500 hover:text-gray-300
                     transition-colors"
          title="Clear chat"
        >
          <Trash2 size={14} />
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-1">
        {messages.length === 0 && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center text-gray-600">
              <div className="text-4xl mb-3">💬</div>
              <p className="text-sm">Ask a question about your documents</p>
              <p className="text-xs mt-1">
                Select specific documents in the panel, or leave all selected to search everything
              </p>
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <MessageBubble
            key={msg.id}
            role={msg.role}
            content={msg.content}
            sources={msg.sources}
            streaming={msg.streaming}
            onPlay={handlePlay}
          />
        ))}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-gray-800">
        <div className="flex items-end gap-2 bg-gray-800 border border-gray-700
                        rounded-xl px-3 py-2 focus-within:border-indigo-600 transition-colors">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything about your documents…"
            rows={1}
            className="flex-1 bg-transparent text-sm text-gray-100 placeholder-gray-500
                       outline-none resize-none max-h-32 leading-relaxed"
            style={{ minHeight: '24px' }}
          />
          <button
            onClick={isStreaming ? handleStop : handleSend}
            disabled={!isStreaming && !input.trim()}
            className={`shrink-0 p-2 rounded-lg transition-colors
              ${isStreaming
                ? 'bg-red-600 hover:bg-red-700 text-white'
                : input.trim()
                  ? 'bg-indigo-600 hover:bg-indigo-700 text-white'
                  : 'text-gray-600 cursor-not-allowed'
              }`}
          >
            {isStreaming ? <StopCircle size={16} /> : <Send size={16} />}
          </button>
        </div>
        <p className="text-xs text-gray-600 mt-1.5 ml-1">
          Enter to send · Shift+Enter for new line
        </p>
      </div>

      {/* Media player */}
      {mediaPlay && (
        <MediaPlayer
          docId={mediaPlay.docId}
          startSeconds={mediaPlay.startSeconds}
          onClose={() => setMediaPlay(null)}
        />
      )}
    </div>
  )
}
