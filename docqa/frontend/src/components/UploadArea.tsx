import { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { Upload, X, CheckCircle, AlertCircle, Loader2, FileAudio, FileVideo, FileText } from 'lucide-react'
import { documentsApi } from '../services/api'
import { useDocStore } from '../store'

interface UploadItem {
  file: File
  progress: number
  status: 'pending' | 'uploading' | 'success' | 'error'
  error?: string
}

const ACCEPTED = {
  'application/pdf': ['.pdf'],
  'audio/mpeg': ['.mp3'],
  'audio/wav': ['.wav'],
  'audio/mp4': ['.m4a'],
  'audio/ogg': ['.ogg'],
  'video/mp4': ['.mp4'],
  'video/webm': ['.webm'],
}

function FileIcon({ type }: { type: string }) {
  if (type.includes('audio')) return <FileAudio size={18} className="text-purple-400" />
  if (type.includes('video')) return <FileVideo size={18} className="text-blue-400" />
  return <FileText size={18} className="text-red-400" />
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export default function UploadArea() {
  const [items, setItems] = useState<UploadItem[]>([])
  const { addDocument } = useDocStore()

  const onDrop = useCallback((accepted: File[]) => {
    const newItems: UploadItem[] = accepted.map((file) => ({
      file,
      progress: 0,
      status: 'pending',
    }))
    setItems((prev) => [...prev, ...newItems])

    newItems.forEach((item) => uploadFile(item))
  }, [])

  const uploadFile = async (item: UploadItem) => {
    const name = item.file.name

    setItems((prev) =>
      prev.map((i) => (i.file === item.file ? { ...i, status: 'uploading' } : i))
    )

    try {
      const res = await documentsApi.upload(item.file, (pct) => {
        setItems((prev) =>
          prev.map((i) => (i.file === item.file ? { ...i, progress: pct } : i))
        )
      })
      addDocument(res.data)
      setItems((prev) =>
        prev.map((i) =>
          i.file === item.file ? { ...i, status: 'success', progress: 100 } : i
        )
      )

      // Poll for processing completion
      pollStatus(res.data.id)
    } catch (err: any) {
      const msg = err.response?.data?.detail ?? 'Upload failed'
      setItems((prev) =>
        prev.map((i) => (i.file === item.file ? { ...i, status: 'error', error: msg } : i))
      )
    }
  }

  const pollStatus = async (docId: string) => {
    const { updateDocument } = useDocStore.getState()
    let attempts = 0
    const poll = async () => {
      try {
        const res = await documentsApi.get(docId)
        updateDocument(docId, res.data)
        if (res.data.status === 'processing' && attempts < 60) {
          attempts++
          setTimeout(poll, 3000)
        }
      } catch {
        // Ignore poll errors silently
      }
    }
    setTimeout(poll, 2000)
  }

  const remove = (file: File) =>
    setItems((prev) => prev.filter((i) => i.file !== file))

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED,
    maxSize: 100 * 1024 * 1024, // 100 MB
  })

  return (
    <div className="space-y-4">
      {/* Drop zone */}
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all
          ${isDragActive
            ? 'border-indigo-500 bg-indigo-500/10'
            : 'border-gray-700 hover:border-gray-500 hover:bg-gray-800/30'
          }`}
      >
        <input {...getInputProps()} />
        <Upload size={36} className="mx-auto mb-3 text-gray-500" />
        <p className="text-gray-300 font-medium mb-1">
          {isDragActive ? 'Drop files here…' : 'Drag & drop files here'}
        </p>
        <p className="text-gray-500 text-sm">
          PDF, MP3, WAV, MP4, WebM — up to 100 MB
        </p>
        <button className="mt-4 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white
                           text-sm rounded-lg transition-colors">
          Browse files
        </button>
      </div>

      {/* Upload queue */}
      {items.length > 0 && (
        <div className="space-y-2">
          {items.map((item) => (
            <div
              key={item.file.name + item.file.size}
              className="bg-gray-800 rounded-lg p-3 flex items-center gap-3"
            >
              <FileIcon type={item.file.type} />

              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm text-gray-200 truncate">{item.file.name}</span>
                  <span className="text-xs text-gray-500 ml-2 shrink-0">
                    {formatBytes(item.file.size)}
                  </span>
                </div>

                {item.status === 'uploading' && (
                  <div className="w-full bg-gray-700 rounded-full h-1.5">
                    <div
                      className="bg-indigo-500 h-1.5 rounded-full transition-all"
                      style={{ width: `${item.progress}%` }}
                    />
                  </div>
                )}

                {item.status === 'success' && (
                  <p className="text-xs text-green-400">Uploaded — processing in background…</p>
                )}

                {item.status === 'error' && (
                  <p className="text-xs text-red-400">{item.error}</p>
                )}
              </div>

              {/* Status icon */}
              <div className="shrink-0">
                {item.status === 'uploading' && (
                  <Loader2 size={16} className="text-indigo-400 animate-spin" />
                )}
                {item.status === 'success' && (
                  <CheckCircle size={16} className="text-green-400" />
                )}
                {item.status === 'error' && (
                  <AlertCircle size={16} className="text-red-400" />
                )}
                {item.status === 'pending' && (
                  <button onClick={() => remove(item.file)}>
                    <X size={16} className="text-gray-500 hover:text-gray-300" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
