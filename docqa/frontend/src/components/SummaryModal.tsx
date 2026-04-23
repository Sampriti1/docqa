// SummaryModal.tsx
import { useEffect, useState } from 'react'
import { X, Loader2 } from 'lucide-react'
import { documentsApi } from '../services/api'
import { Document } from '../store'

export default function SummaryModal({ doc, onClose }: { doc: Document; onClose: () => void }) {
  const [data, setData] = useState<{ summary: string; key_topics: string[] } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    documentsApi.summary(doc.id)
      .then((r) => setData(r.data))
      .catch((e) => setError(e.response?.data?.detail ?? 'Failed to load summary'))
      .finally(() => setLoading(false))
  }, [doc.id])

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
         onClick={onClose}>
      <div className="bg-gray-900 rounded-2xl p-6 w-[90vw] max-w-xl max-h-[80vh] overflow-y-auto
                      border border-gray-700 shadow-2xl"
           onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between mb-4">
          <div>
            <h2 className="text-base font-semibold text-white">Summary</h2>
            <p className="text-xs text-gray-400 mt-0.5 truncate max-w-xs">{doc.filename}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white p-1">
            <X size={18} />
          </button>
        </div>

        {loading && (
          <div className="flex justify-center py-8">
            <Loader2 className="animate-spin text-indigo-400" size={24} />
          </div>
        )}

        {error && <p className="text-red-400 text-sm">{error}</p>}

        {data && (
          <div className="space-y-4">
            <p className="text-sm text-gray-200 leading-relaxed whitespace-pre-wrap">
              {data.summary}
            </p>
            {data.key_topics?.length > 0 && (
              <div>
                <p className="text-xs font-medium text-gray-400 mb-2 uppercase tracking-wide">
                  Key Topics
                </p>
                <div className="flex flex-wrap gap-2">
                  {data.key_topics.map((t) => (
                    <span key={t}
                          className="px-2.5 py-1 bg-indigo-900/40 border border-indigo-800
                                     text-indigo-300 text-xs rounded-full">
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
