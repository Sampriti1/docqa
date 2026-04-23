import { useEffect } from 'react'
import { documentsApi } from '../services/api'
import { useDocStore } from '../store'
import UploadArea from '../components/UploadArea'
import DocumentList from '../components/DocumentList'
import ChatBox from '../components/ChatBox'
import { RefreshCw } from 'lucide-react'

export default function DashboardPage() {
  const { setDocuments, selectedDocIds, clearSelection } = useDocStore()

  const fetchDocs = async () => {
    try {
      const res = await documentsApi.list()
      setDocuments(res.data.documents)
    } catch {
      // Silent fail — user sees empty state
    }
  }

  useEffect(() => {
    fetchDocs()
  }, [])

  return (
    <div className="flex h-full">
      {/* Left panel — upload + documents */}
      <div className="w-96 border-r border-gray-800 flex flex-col overflow-hidden">
        {/* Upload section */}
        <div className="p-4 border-b border-gray-800">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-white">Upload</h2>
          </div>
          <UploadArea />
        </div>

        {/* Documents section */}
        <div className="flex-1 overflow-y-auto p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-white">
              Documents
              {selectedDocIds.length > 0 && (
                <span className="ml-2 text-xs text-indigo-400">
                  ({selectedDocIds.length} selected)
                </span>
              )}
            </h2>
            <div className="flex items-center gap-2">
              {selectedDocIds.length > 0 && (
                <button
                  onClick={clearSelection}
                  className="text-xs text-gray-500 hover:text-gray-300 transition-colors"
                >
                  Clear
                </button>
              )}
              <button
                onClick={fetchDocs}
                className="p-1.5 rounded-lg hover:bg-gray-800 text-gray-500
                           hover:text-gray-300 transition-colors"
                title="Refresh"
              >
                <RefreshCw size={13} />
              </button>
            </div>
          </div>

          <DocumentList />
        </div>

        {/* Hint */}
        <div className="p-3 border-t border-gray-800">
          <p className="text-xs text-gray-600 text-center">
            Click documents to select them for targeted Q&A
          </p>
        </div>
      </div>

      {/* Right panel — chatbot */}
      <div className="flex-1 overflow-hidden">
        <ChatBox />
      </div>
    </div>
  )
}
