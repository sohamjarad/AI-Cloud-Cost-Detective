import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { History as HistoryIcon, Loader2, ArrowRight, ShieldAlert, Landmark, Calendar } from 'lucide-react'

interface HistoryEntry {
  id: number
  resource_group: string
  resources_scanned: number
  issues_found: number
  estimated_savings: string
  analysis_result: any
  status: string
  created_at: string
}

export default function History() {
  const [history, setHistory] = useState<HistoryEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    fetchHistory()
  }, [])

  const fetchHistory = async () => {
    setError('')
    setLoading(true)
    const token = localStorage.getItem('token')
    try {
      const res = await fetch('http://localhost:8000/api/history', {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to load analysis history')
      }
      setHistory(data.analyses || [])
    } catch (err: any) {
      setError(err.message || 'An error occurred loading history')
    } finally {
      setLoading(false)
    }
  }

  const handleRowClick = (entry: HistoryEntry) => {
    navigate('/report', { state: { report: entry } })
  }

  const formatDate = (isoString: string) => {
    try {
      const date = new Date(isoString)
      return date.toLocaleDateString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      })
    } catch {
      return isoString
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      <div className="flex items-center space-x-3 mb-8">
        <HistoryIcon className="w-8 h-8 text-cyan-400" />
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Investigation History</h1>
          <p className="text-slate-400 text-sm mt-0.5">Browse past resource scans and cost optimization reports.</p>
        </div>
      </div>

      {error && (
        <div className="bg-red-950/40 border border-red-900/30 text-red-400 text-sm px-4 py-3 rounded-xl mb-6">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex flex-col items-center justify-center py-20 text-slate-400 space-y-3">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-sm">Retrieving cost records database...</span>
        </div>
      ) : history.length === 0 ? (
        <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-12 text-center backdrop-blur-md">
          <ShieldAlert className="w-12 h-12 text-slate-600 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-slate-300">No records found</h3>
          <p className="text-slate-500 text-sm mt-1 mb-6">You haven't run any cost analyses yet.</p>
          <button
            onClick={() => navigate('/')}
            className="bg-cyan-600 hover:bg-cyan-500 text-white font-medium px-5 py-2.5 rounded-xl transition-all"
          >
            Run Your First Scan
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {history.map(entry => (
            <div
              key={entry.id}
              onClick={() => handleRowClick(entry)}
              className="bg-slate-900/40 border border-slate-800 hover:border-cyan-500/40 hover:bg-slate-900/60 rounded-2xl p-5 backdrop-blur-md shadow-md cursor-pointer transition-all duration-200 flex flex-col md:flex-row md:items-center justify-between gap-4 group"
            >
              <div className="space-y-1">
                <h3 className="text-lg font-bold text-slate-200 group-hover:text-cyan-400 transition-colors">
                  {entry.resource_group}
                </h3>
                <div className="flex items-center space-x-4 text-xs text-slate-550">
                  <span className="flex items-center space-x-1">
                    <Calendar className="w-3.5 h-3.5" />
                    <span>{formatDate(entry.created_at)}</span>
                  </span>
                  <span>•</span>
                  <span>{entry.resources_scanned} resources scanned</span>
                </div>
              </div>

              <div className="flex items-center space-x-6">
                <div className="flex items-center space-x-2 bg-slate-950/40 border border-slate-800 px-3 py-1.5 rounded-xl">
                  <ShieldAlert className={`w-4 h-4 ${entry.issues_found > 0 ? 'text-amber-400' : 'text-slate-500'}`} />
                  <span className="text-sm font-semibold text-slate-300">{entry.issues_found} issues</span>
                </div>
                
                <div className="flex items-center space-x-2 bg-emerald-950/20 border border-emerald-900/20 px-3 py-1.5 rounded-xl">
                  <Landmark className="w-4 h-4 text-emerald-400" />
                  <span className="text-sm font-bold text-emerald-400">{entry.estimated_savings}</span>
                </div>
                
                <ArrowRight className="w-5 h-5 text-slate-500 group-hover:text-cyan-400 group-hover:translate-x-1 transition-all" />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
