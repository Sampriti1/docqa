import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Brain, Loader2 } from 'lucide-react'
import { authApi } from '../services/api'
import { useAuthStore } from '../store'

export default function RegisterPage() {
  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const { setUser } = useAuthStore()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await authApi.register({ email, username, password })
      setUser(res.data.user, res.data.access_token)
      navigate('/')
    } catch (err: any) {
      setError(err.response?.data?.detail ?? 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="w-14 h-14 bg-indigo-600 rounded-2xl flex items-center justify-center
                          mx-auto mb-4 shadow-lg shadow-indigo-900/50">
            <Brain size={28} className="text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white">Create account</h1>
          <p className="text-gray-400 text-sm mt-1">Start querying your documents with AI</p>
        </div>

        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-6 shadow-xl">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">Email</label>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com" required
                className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5
                           text-sm text-gray-100 placeholder-gray-600 outline-none
                           focus:border-indigo-600 transition-colors" />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">Username</label>
              <input type="text" value={username} onChange={(e) => setUsername(e.target.value)}
                placeholder="johndoe" required minLength={3} maxLength={50}
                className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5
                           text-sm text-gray-100 placeholder-gray-600 outline-none
                           focus:border-indigo-600 transition-colors" />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">Password</label>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                placeholder="Min 8 characters" required minLength={8}
                className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5
                           text-sm text-gray-100 placeholder-gray-600 outline-none
                           focus:border-indigo-600 transition-colors" />
            </div>

            {error && (
              <p className="text-red-400 text-xs bg-red-900/20 border border-red-900/50
                            rounded-lg px-3 py-2">{error}</p>
            )}

            <button type="submit" disabled={loading}
              className="w-full bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60
                         text-white font-medium py-2.5 rounded-xl text-sm transition-colors
                         flex items-center justify-center gap-2">
              {loading && <Loader2 size={15} className="animate-spin" />}
              Create account
            </button>
          </form>

          <p className="text-center text-xs text-gray-500 mt-4">
            Already have an account?{' '}
            <Link to="/login" className="text-indigo-400 hover:text-indigo-300">Sign in</Link>
          </p>
        </div>
      </div>
    </div>
  )
}
