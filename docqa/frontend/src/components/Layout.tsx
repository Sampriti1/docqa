import { FileText, MessageSquare, LogOut, Brain } from 'lucide-react'
import { useAuthStore } from '../store'

interface LayoutProps {
  children: React.ReactNode
}

export default function Layout({ children }: LayoutProps) {
  const { user, logout } = useAuthStore()

  return (
    <div className="flex h-screen bg-gray-950 text-gray-100 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 border-r border-gray-800 flex flex-col">
        {/* Logo */}
        <div className="p-5 border-b border-gray-800 flex items-center gap-3">
          <div className="w-9 h-9 bg-indigo-600 rounded-lg flex items-center justify-center">
            <Brain size={20} className="text-white" />
          </div>
          <div>
            <div className="font-semibold text-white text-sm">DocQA</div>
            <div className="text-xs text-gray-400">AI-Powered Q&A</div>
          </div>
        </div>

        {/* Nav links */}
        <nav className="flex-1 p-4 space-y-1">
          <a
            href="#docs"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm
                       text-gray-300 hover:bg-gray-800 hover:text-white transition-colors"
          >
            <FileText size={16} />
            Documents
          </a>
          <a
            href="#chat"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm
                       text-gray-300 hover:bg-gray-800 hover:text-white transition-colors"
          >
            <MessageSquare size={16} />
            Chat
          </a>
        </nav>

        {/* User footer */}
        <div className="p-4 border-t border-gray-800">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-indigo-600 rounded-full flex items-center
                            justify-center text-xs font-bold text-white">
              {user?.username?.[0]?.toUpperCase() ?? '?'}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-sm font-medium text-white truncate">
                {user?.username}
              </div>
              <div className="text-xs text-gray-400 truncate">{user?.email}</div>
            </div>
            <button
              onClick={logout}
              className="text-gray-400 hover:text-red-400 transition-colors"
              title="Logout"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-hidden">{children}</main>
    </div>
  )
}
