import { useEffect, useState, useRef } from 'react'
import { X, Loader2, Play, Clock } from 'lucide-react'
import { documentsApi } from '../services/api'
import { Document, TimestampEntry } from '../store'

export default function TimestampsModal({ doc, onClose }: { doc: Document; onClose: () => void }) {
  const [entries, setEntries] = useState<TimestampEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [playing, setPlaying] = useState<number | null>(null)
  const mediaRef = useRef<HTMLAudioElement | HTMLVideoElement | null>(null)
  const fileUrl = documentsApi.fileUrl(doc.id)

  useEffect(() => {
    documentsApi.timestamps(doc.id)
      .then((r) => setEntries(r.data.entries ?? []))
      .catch((e) => setError(e.response?.data?.detail ?? 'Failed to load timestamps'))
      .finally(() => setLoading(false))
  }, [doc.id])

  const playAt = (seconds: number) => {
    setPlaying(seconds)
    const el = mediaRef.current
    if (el) {
      el.currentTime = seconds
      el.play().catch(() => {})
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
         onClick={onClose}>
      <div className="bg-gray-900 rounded-2xl p-6 w-[90vw] max-w-xl max-h-[85vh] flex flex-col
                      border border-gray-700 shadow-2xl"
           onClick={(e) => e.stopPropagation()}>

        {/* Header */}
        <div className="flex items-start justify-between mb-4 shrink-0">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Clock size={16} className="text-indigo-400" />
              Timestamps
            </h2>
            <p className="text-xs text-gray-400 mt-0.5 truncate max-w-xs">{doc.filename}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white p-1">
            <X size={18} />
          </button>
        </div>

        {/* Media player */}
        {doc.file_type === 'video' ? (
          <video
            ref={mediaRef as any}
            src={fileUrl}
            controls
            className="w-full rounded-lg mb-4 max-h-40 shrink-0"
          />
        ) : (
          <audio
            ref={mediaRef as any}
            src={fileUrl}
            controls
            className="w-full mb-4 shrink-0"
          />
        )}

        {/* Entries */}
        <div className="overflow-y-auto flex-1 space-y-2">
          {loading && (
            <div className="flex justify-center py-8">
              <Loader2 className="animate-spin text-indigo-400" size={24} />
            </div>
          )}

          {error && <p className="text-red-400 text-sm">{error}</p>}

          {!loading && entries.length === 0 && (
            <p className="text-gray-500 text-sm text-center py-8">
              No timestamps extracted for this file.
            </p>
          )}

          {entries.map((entry, i) => (
            <div
              key={i}
              className={`group flex items-start gap-3 p-3 rounded-xl border transition-all cursor-pointer
                ${playing === entry.timestamp_seconds
                  ? 'bg-indigo-900/30 border-indigo-700'
                  : 'bg-gray-800/50 border-gray-700/50 hover:border-gray-600'
                }`}
              onClick={() => playAt(entry.timestamp_seconds)}
            >
              {/* Timestamp badge */}
              <div className="shrink-0 mt-0.5">
                <span className="font-mono text-xs bg-gray-700 text-indigo-300 px-2 py-1 rounded-lg">
                  {entry.timestamp_formatted}
                </span>
              </div>

              {/* Content */}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-200">{entry.topic}</p>
                {entry.excerpt && (
                  <p className="text-xs text-gray-500 mt-0.5 line-clamp-2 italic">
                    "{entry.excerpt}"
                  </p>
                )}
              </div>

              {/* Play button */}
              <button
                className="shrink-0 p-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500
                           text-white opacity-0 group-hover:opacity-100 transition-opacity"
                title={`Play from ${entry.timestamp_formatted}`}
              >
                <Play size={12} fill="currentColor" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
