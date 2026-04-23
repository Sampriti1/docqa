import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Brain, Loader2 } from 'lucide-react'
import { authApi } from '../services/api'
import { useAuthStore } from '../store'

function AuthCard({ children, title, subtitle }: {
  children: React.ReactNode
  title: string
  subtitle: string
}) {
  return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="w-14 h-14 bg-indigo-600 rounded-2xl flex items-center justify-center
                          mx-auto mb-4 shadow-lg shadow-indigo-900/50">
            <Brain size={28} className="text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white">{title}</h1>
          <p className="text-gray-400 text-sm mt-1">{subtitle}</p>
        </div>

        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-6 shadow-xl">
          {children}
        </div>
      </div>
    </div>
  )
}

function FormField({ label, type, value, onChange, placeholder }: {
  label: string
  type: string
  value: string
  onChange: (v: string) => void
  placeholder?: string
}) {
  return (
    <div>
      <label className="block text-xs font-medium text-gray-400 mb-1.5">{label}</label>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm
                   text-gray-100 placeholder-gray-600 outline-none
                   focus:border-indigo-600 transition-colors"
        required
      />
    </div>
  )
}

// ── Login ─────────────────────────────────────────────────────────────────────

export default function LoginPage() {
  const [email, setEmail] = useState('')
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
      const res = await authApi.login({ email, password })
      setUser(res.data.user, res.data.access_token)
      navigate('/')
    } catch (err: any) {
      setError(err.response?.data?.detail ?? 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthCard title="Welcome back" subtitle="Sign in to your DocQA account">
      <form onSubmit={handleSubmit} className="space-y-4">
        <FormField label="Email" type="email" value={email} onChange={setEmail}
                   placeholder="you@example.com" />
        <FormField label="Password" type="password" value={password} onChange={setPassword}
                   placeholder="••••••••" />

        {error && (
          <p className="text-red-400 text-xs bg-red-900/20 border border-red-900/50
                        rounded-lg px-3 py-2">{error}</p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60
                     text-white font-medium py-2.5 rounded-xl text-sm transition-colors
                     flex items-center justify-center gap-2"
        >
          {loading && <Loader2 size={15} className="animate-spin" />}
          Sign in
        </button>
      </form>

      <p className="text-center text-xs text-gray-500 mt-4">
        Don't have an account?{' '}
        <Link to="/register" className="text-indigo-400 hover:text-indigo-300">
          Sign up
        </Link>
      </p>
    </AuthCard>
  )
}
