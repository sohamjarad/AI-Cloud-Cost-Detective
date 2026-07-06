import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Play, FolderOpen, AlertCircle } from 'lucide-react'
import ProgressTracker from '../components/ProgressTracker'

export default function Dashboard() {
  const [resourceGroups, setResourceGroups] = useState<string[]>([])
  const [selectedGroup, setSelectedGroup] = useState('')
  const [loadingGroups, setLoadingGroups] = useState(true)
  const [error, setError] = useState('')
  const [analysisStatus, setAnalysisStatus] = useState<'idle' | 'Pending' | 'Scanning' | 'Analyzing' | 'Storing' | 'Completed' | 'Failed'>('idle')
  const [progressMessage, setProgressMessage] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    fetchResourceGroups()
  }, [])

  const fetchResourceGroups = async () => {
    setError('')
    setLoadingGroups(true)
    const token = localStorage.getItem('token')
    try {
      const res = await fetch('http://localhost:8000/api/resource-groups', {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to load resource groups')
      }
      setResourceGroups(data.resource_groups || [])
      if (data.resource_groups && data.resource_groups.length > 0) {
        setSelectedGroup(data.resource_groups[0])
      }
    } catch (err: any) {
      setError(err.message || 'Error listing resource groups. Make sure AWS CLI is configured.')
    } finally {
      setLoadingGroups(false)
    }
  }

  const handleRunAnalysis = async () => {
    if (!selectedGroup) return
    setError('')
    setAnalysisStatus('Pending')
    setProgressMessage('Initializing analysis...')

    const token = localStorage.getItem('token')
    try {
      // 1. Post to initiate analysis
      const res = await fetch('http://localhost:8000/api/analyze', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ resource_group: selectedGroup })
      })

      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to initialize analysis')
      }

      const analysisId = data.analysis_id
      
      // 2. Connect to WebSocket
      const ws = new WebSocket(`ws://localhost:8000/ws/progress/${analysisId}`)

      ws.onmessage = (event) => {
        const payload = JSON.parse(event.data)
        if (payload.status === 'progress') {
          setProgressMessage(payload.message)
          if (payload.message.includes('Scanning')) {
            setAnalysisStatus('Scanning')
          } else if (payload.message.includes('Analyzing')) {
            setAnalysisStatus('Analyzing')
          } else if (payload.message.includes('Storing')) {
            setAnalysisStatus('Storing')
          }
        } else if (payload.status === 'error') {
          setAnalysisStatus('Failed')
          setProgressMessage(payload.message)
          ws.close()
        } else if (payload.status === 'complete') {
          setAnalysisStatus('Completed')
          setProgressMessage('Analysis completed successfully!')
          ws.close()
          
          // Redirect to report view after a short delay
          setTimeout(() => {
            navigate('/report', { state: { report: payload.analysis } })
          }, 1000)
        }
      }

      ws.onerror = () => {
        setAnalysisStatus('Failed')
        setProgressMessage('WebSocket connection error')
      }

      ws.onclose = () => {
        console.log('Progress tracking closed')
      }

    } catch (err: any) {
      setAnalysisStatus('Failed')
      setProgressMessage(err.message || 'An error occurred')
    }
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-8 backdrop-blur-md shadow-2xl mb-8">
        <div className="flex items-center space-x-3 mb-6">
          <FolderOpen className="w-8 h-8 text-cyan-400" />
          <div>
            <h1 className="text-2xl font-bold text-slate-100">Detective Console</h1>
            <p className="text-slate-400 text-sm mt-0.5">Select an AWS Resource Group to initiate a cost scan.</p>
          </div>
        </div>

        {error && (
          <div className="flex items-start space-x-3 bg-red-950/40 border border-red-900/30 text-red-400 text-sm px-4 py-3 rounded-xl mb-6">
            <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Connection Issue</p>
              <p className="mt-0.5">{error}</p>
              <button 
                onClick={fetchResourceGroups}
                className="mt-2 text-cyan-400 hover:text-cyan-300 font-semibold underline text-xs focus:outline-none"
              >
                Retry Loading
              </button>
            </div>
          </div>
        )}

        <div className="space-y-6">
          <div>
            <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">AWS Resource Group</label>
            {loadingGroups ? (
              <div className="w-full bg-slate-950 border border-slate-800 rounded-xl py-3 px-4 text-slate-500 text-sm flex items-center space-x-2">
                <div className="w-4 h-4 border-2 border-slate-700 border-t-cyan-500 rounded-full animate-spin" />
                <span>Scanning AWS account for resource groups...</span>
              </div>
            ) : (
              <select
                disabled={analysisStatus !== 'idle' && analysisStatus !== 'Completed' && analysisStatus !== 'Failed'}
                value={selectedGroup}
                onChange={e => setSelectedGroup(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl py-3 px-4 text-slate-200 focus:outline-none focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500 transition-all text-sm cursor-pointer"
              >
                {resourceGroups.length === 0 ? (
                  <option value="">No resource groups found</option>
                ) : (
                  resourceGroups.map(rg => (
                    <option key={rg} value={rg}>{rg}</option>
                  ))
                )}
              </select>
            )}
          </div>

          <button
            onClick={handleRunAnalysis}
            disabled={!selectedGroup || (analysisStatus !== 'idle' && analysisStatus !== 'Completed' && analysisStatus !== 'Failed')}
            className="w-full flex items-center justify-center space-x-2 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white font-semibold py-3.5 rounded-xl transition-all duration-200 hover:shadow-lg hover:shadow-cyan-500/20 active:scale-[0.98] disabled:opacity-50"
          >
            <Play className="w-5 h-5 fill-current" />
            <span>Investigate Resource Group</span>
          </button>
        </div>
      </div>

      <ProgressTracker currentMessage={progressMessage} status={analysisStatus} />
    </div>
  )
}
