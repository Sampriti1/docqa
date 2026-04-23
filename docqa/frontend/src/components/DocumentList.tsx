import { useState } from 'react'
import {
  FileText, FileAudio, FileVideo, Trash2, Eye, Clock,
  CheckCircle, Loader2, AlertCircle, Tag
} from 'lucide-react'
import { useDocStore, Document } from '../store'
import { documentsApi } from '../services/api'
import SummaryModal from './SummaryModal'
import TimestampsModal from './TimestampsModal'

function StatusBadge({ status }: { status: Document['status'] }) {
  const styles = {
    ready: 'bg-green-900/50 text-green-400 border border-green-800',
    processing: 'bg-yellow-900/50 text-yellow-400 border border-yellow-800',
    error: 'bg-red-900/50 text-red-400 border border-red-800',
  }
  const icons = {
    ready: <CheckCircle size={11} />,
    processing: <Loader2 size={11} className="animate-spin" />,
    error: <AlertCircle size={11} />,
  }
  return (
    <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full ${styles[status]}`}>
      {icons[status]} {status}
    </span>
  )
}

function FileIcon({ type }: { type: Document['file_type'] }) {
  if (type === 'audio') return <FileAudio size={20} className="text-purple-400" />
  if (type === 'video') return <FileVideo size={20} className="text-blue-400" />
  return <FileText size={20} className="text-red-400" />
}

function formatBytes(b: number) {
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(0)} KB`
  return `${(b / 1024 / 1024).toFixed(1)} MB`
}

function formatDuration(secs?: number) {
  if (!secs) return null
  const m = Math.floor(secs / 60)
  const s = Math.floor(secs % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

export default function DocumentList() {
  const { documents, selectedDocIds, toggleDocSelection, removeDocument } = useDocStore()
  const [summaryDoc, setSummaryDoc] = useState<Document | null>(null)
  const [tsDoc, setTsDoc] = useState<Document | null>(null)

  const handleDelete = async (doc: Document) => {
    if (!confirm(`Delete "${doc.filename}"?`)) return
    try {
      await documentsApi.delete(doc.id)
      removeDocument(doc.id)
    } catch (err: any) {
      alert(err.response?.data?.detail ?? 'Delete failed')
    }
  }

  if (documents.length === 0) {
    return (
      <div className="text-center py-12 text-gray-500">
        <FileText size={40} className="mx-auto mb-3 opacity-30" />
        <p className="text-sm">No documents yet. Upload one above.</p>
      </div>
    )
  }

  return (
    <>
      <div className="space-y-2">
        {documents.map((doc) => {
          const selected = selectedDocIds.includes(doc.id)
          return (
            <div
              key={doc.id}
              onClick={() => doc.status === 'ready' && toggleDocSelection(doc.id)}
              className={`group flex items-center gap-3 p-3 rounded-xl border transition-all cursor-pointer
                ${selected
                  ? 'bg-indigo-900/30 border-indigo-700'
                  : 'bg-gray-800/50 border-gray-800 hover:border-gray-700'
                }
                ${doc.status !== 'ready' ? 'opacity-70 cursor-default' : ''}
              `}
            >
              {/* Checkbox */}
              <div
                className={`w-4 h-4 rounded border-2 flex items-center justify-center shrink-0
                  ${selected ? 'bg-indigo-600 border-indigo-600' : 'border-gray-600'}`}
                onClick={(e) => { e.stopPropagation(); doc.status === 'ready' && toggleDocSelection(doc.id) }}
              >
                {selected && <CheckCircle size={10} className="text-white" />}
              </div>

              <FileIcon type={doc.file_type} />

              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-0.5">
                  <span className="text-sm font-medium text-gray-200 truncate">
                    {doc.filename}
                  </span>
                  <StatusBadge status={doc.status} />
                </div>
                <div className="flex items-center gap-3 text-xs text-gray-500">
                  <span>{formatBytes(doc.size_bytes)}</span>
                  {doc.page_count && <span>{doc.page_count} pages</span>}
                  {doc.duration_seconds && <span>{formatDuration(doc.duration_seconds)}</span>}
                  {doc.chunk_count && <span>{doc.chunk_count} chunks</span>}
                </div>
              </div>

              {/* Action buttons — show on hover */}
              {doc.status === 'ready' && (
                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity"
                     onClick={(e) => e.stopPropagation()}>
                  <button
                    onClick={() => setSummaryDoc(doc)}
                    title="View summary"
                    className="p-1.5 rounded-lg hover:bg-gray-700 text-gray-400 hover:text-white"
                  >
                    <Eye size={14} />
                  </button>

                  {(doc.file_type === 'audio' || doc.file_type === 'video') && (
                    <button
                      onClick={() => setTsDoc(doc)}
                      title="View timestamps"
                      className="p-1.5 rounded-lg hover:bg-gray-700 text-gray-400 hover:text-white"
                    >
                      <Clock size={14} />
                    </button>
                  )}

                  <button
                    onClick={() => handleDelete(doc)}
                    title="Delete"
                    className="p-1.5 rounded-lg hover:bg-red-900/50 text-gray-400 hover:text-red-400"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* Modals */}
      {summaryDoc && (
        <SummaryModal doc={summaryDoc} onClose={() => setSummaryDoc(null)} />
      )}
      {tsDoc && (
        <TimestampsModal doc={tsDoc} onClose={() => setTsDoc(null)} />
      )}
    </>
  )
}
