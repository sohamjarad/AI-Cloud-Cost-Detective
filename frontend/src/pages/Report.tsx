import React, { useState } from 'react'
import { useLocation, Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, Landmark, AlertTriangle, ShieldAlert, Check, Copy } from 'lucide-react'

interface Issue {
  resource_name: string
  resource_type: string
  severity: 'high' | 'medium' | 'low'
  description: string
  estimated_savings: string
  fix_command: string
}

interface ReportData {
  id?: number
  resource_group: string
  resources_scanned: number
  issues_found: number
  estimated_savings: string
  analysis_result: {
    summary: string
    estimated_monthly_savings: string
    issues: Issue[]
  }
}

export default function Report() {
  const location = useLocation()
  const navigate = useNavigate()
  const report = location.state?.report as ReportData | undefined
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null)

  if (!report) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-12 text-center">
        <AlertTriangle className="w-12 h-12 text-amber-500 mx-auto mb-4 animate-bounce" />
        <h2 className="text-xl font-bold text-slate-200">No Report Loaded</h2>
        <p className="text-slate-400 text-sm mt-1">Please select a resource group to analyze first.</p>
        <Link to="/" className="mt-6 inline-flex items-center space-x-2 bg-cyan-600 hover:bg-cyan-500 text-white font-medium px-4 py-2 rounded-xl transition-all">
          <ArrowLeft className="w-4 h-4" />
          <span>Go to Console</span>
        </Link>
      </div>
    )
  }

  const handleCopy = (command: string, index: number) => {
    navigator.clipboard.writeText(command)
    setCopiedIndex(index)
    setTimeout(() => setCopiedIndex(null), 2000)
  }

  const issues = report.analysis_result?.issues || []

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      {/* Back navigation */}
      <button
        onClick={() => navigate(-1)}
        className="flex items-center space-x-2 text-slate-400 hover:text-cyan-400 transition-colors mb-6 text-sm font-medium"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back</span>
      </button>

      {/* Header Info */}
      <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-8 backdrop-blur-md shadow-2xl mb-8">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <span className="text-xs font-semibold text-cyan-400 uppercase tracking-widest">Analysis Report</span>
            <h1 className="text-3xl font-bold text-slate-100 mt-1">{report.resource_group}</h1>
            <p className="text-slate-400 text-sm mt-1">
              Scanned <strong className="text-slate-200">{report.resources_scanned}</strong> resources and found{' '}
              <strong className="text-slate-200">{report.issues_found}</strong> potential cost issues.
            </p>
          </div>
          
          <div className="flex items-center space-x-4 bg-slate-950/60 border border-slate-800 rounded-2xl p-4 flex-shrink-0">
            <div className="p-3 bg-emerald-950/40 rounded-xl border border-emerald-500/20">
              <Landmark className="w-6 h-6 text-emerald-400" />
            </div>
            <div>
              <p className="text-xs text-slate-500 font-semibold uppercase tracking-wider">Est. Monthly Savings</p>
              <p className="text-2xl font-bold text-emerald-400 mt-0.5">{report.estimated_savings || report.analysis_result?.estimated_monthly_savings}</p>
            </div>
          </div>
        </div>

        <div className="mt-8 border-t border-slate-800 pt-6">
          <h3 className="text-sm font-semibold text-slate-300 mb-2 uppercase tracking-wide">Executive Summary</h3>
          <p className="text-slate-300 text-sm leading-relaxed">{report.analysis_result?.summary}</p>
        </div>
      </div>

      {/* Cost Issues List */}
      <h2 className="text-xl font-bold text-slate-200 mb-6 flex items-center space-x-2">
        <ShieldAlert className="w-5 h-5 text-cyan-400" />
        <span>Cost Optimization Issues ({issues.length})</span>
      </h2>

      {issues.length === 0 ? (
        <div className="bg-slate-900/20 border border-slate-800 rounded-2xl p-8 text-center text-slate-400">
          No cost optimization issues detected in this resource group!
        </div>
      ) : (
        <div className="space-y-6">
          {issues.map((issue, idx) => (
            <div key={idx} className="bg-slate-900/40 border border-slate-800 rounded-2xl p-6 backdrop-blur-md shadow-lg">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div className="flex items-center space-x-3">
                  <span className={`px-2.5 py-1 rounded-md text-xs font-semibold uppercase tracking-wider ${
                    issue.severity === 'high' ? 'bg-red-500/10 text-red-400 border border-red-500/20' :
                    issue.severity === 'medium' ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20' :
                    'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20'
                  }`}>
                    {issue.severity}
                  </span>
                  <h3 className="font-semibold text-slate-100 text-lg">{issue.resource_name}</h3>
                </div>
                <div className="text-right">
                  <span className="text-xs text-slate-500 block">Potential Savings</span>
                  <span className="text-sm font-bold text-emerald-400">{issue.estimated_savings}</span>
                </div>
              </div>

              <div className="mb-4">
                <span className="text-xs text-slate-500 block uppercase tracking-wider font-semibold">Resource Type</span>
                <span className="text-sm text-slate-300 font-mono">{issue.resource_type}</span>
              </div>

              <div className="mb-5">
                <span className="text-xs text-slate-500 block uppercase tracking-wider font-semibold mb-1">Description</span>
                <p className="text-sm text-slate-300 leading-relaxed">{issue.description}</p>
              </div>

              {issue.fix_command && (
                <div>
                  <span className="text-xs text-slate-500 block uppercase tracking-wider font-semibold mb-2">AWS CLI Fix Action</span>
                  <div className="relative bg-slate-950 rounded-xl p-4 font-mono text-xs text-slate-200 border border-slate-800 flex items-center justify-between group overflow-x-auto">
                    <pre className="whitespace-pre-wrap select-all pr-8">{issue.fix_command}</pre>
                    <button
                      onClick={() => handleCopy(issue.fix_command, idx)}
                      className="absolute right-3 top-3 p-2 rounded-lg bg-slate-900 border border-slate-800 text-slate-400 hover:text-cyan-400 hover:border-cyan-500/40 hover:bg-slate-800 transition-all focus:outline-none"
                      title="Copy code command"
                    >
                      {copiedIndex === idx ? (
                        <Check className="w-4 h-4 text-emerald-400" />
                      ) : (
                        <Copy className="w-4 h-4" />
                      )}
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
