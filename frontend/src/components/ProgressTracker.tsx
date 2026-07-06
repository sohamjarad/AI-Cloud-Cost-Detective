import React from 'react'
import { CheckCircle2, Circle, Loader2 } from 'lucide-react'

interface ProgressTrackerProps {
  currentMessage: string
  status: 'Pending' | 'Scanning' | 'Analyzing' | 'Storing' | 'Completed' | 'Failed' | 'idle'
}

export default function ProgressTracker({ currentMessage, status }: ProgressTrackerProps) {
  const steps = [
    { key: 'fetching', label: 'Fetching Resource Groups', trigger: 'Fetching resource groups...' },
    { key: 'scanning', label: 'Scanning Resource Group', trigger: 'Scanning resources in' },
    { key: 'analyzing', label: 'Analyzing Costs with AI', trigger: 'Analyzing costs with AI...' },
    { key: 'storing', label: 'Storing Analysis History', trigger: 'Storing results...' },
    { key: 'complete', label: 'Analysis Complete', trigger: 'Analysis complete' }
  ]

  const getStepStatus = (stepTrigger: string, index: number) => {
    if (status === 'Failed') return 'failed'
    if (status === 'Completed') return 'completed'
    
    // Find index of current active step based on currentMessage
    let activeIndex = -1
    for (let i = 0; i < steps.length; i++) {
      if (currentMessage.toLowerCase().includes(steps[i].trigger.toLowerCase())) {
        activeIndex = i
      }
    }
    
    // Fallback overrides based on status
    if (status === 'Scanning' && activeIndex < 1) activeIndex = 1
    if (status === 'Analyzing' && activeIndex < 2) activeIndex = 2
    
    if (activeIndex === -1) {
      return index === 0 && status !== 'idle' ? 'active' : 'pending'
    }

    if (index < activeIndex) return 'completed'
    if (index === activeIndex) return 'active'
    return 'pending'
  }

  if (status === 'idle') return null

  return (
    <div className="w-full max-w-xl mx-auto bg-slate-900/60 border border-slate-800 rounded-2xl p-6 backdrop-blur-md shadow-xl my-6">
      <h3 className="text-lg font-semibold text-slate-100 mb-4 flex items-center justify-between">
        <span>Analysis Progress</span>
        {status !== 'Completed' && status !== 'Failed' && (
          <Loader2 className="w-5 h-5 text-cyan-400 animate-spin" />
        )}
      </h3>
      
      <div className="space-y-4">
        {steps.map((step, idx) => {
          const stepStatus = getStepStatus(step.trigger, idx)
          return (
            <div key={step.key} className="flex items-start space-x-3">
              <div className="flex-shrink-0 mt-0.5">
                {stepStatus === 'completed' && (
                  <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                )}
                {stepStatus === 'active' && (
                  <Loader2 className="w-5 h-5 text-cyan-400 animate-spin" />
                )}
                {stepStatus === 'pending' && (
                  <Circle className="w-5 h-5 text-slate-600" />
                )}
                {stepStatus === 'failed' && idx === steps.length - 1 && (
                  <Circle className="w-5 h-5 text-red-500 fill-red-500/20" />
                )}
                {stepStatus === 'failed' && idx !== steps.length - 1 && (
                  <CheckCircle2 className="w-5 h-5 text-slate-600" />
                )}
              </div>
              <div className="flex-grow">
                <p className={`text-sm font-medium ${
                  stepStatus === 'active' ? 'text-cyan-400 font-semibold' :
                  stepStatus === 'completed' ? 'text-slate-400' :
                  'text-slate-600'
                }`}>
                  {step.label}
                </p>
                {stepStatus === 'active' && (
                  <p className="text-xs text-slate-400 mt-1 italic animate-pulse">
                    {currentMessage}
                  </p>
                )}
              </div>
            </div>
          )
        })}
      </div>
      
      {status === 'Failed' && (
        <div className="mt-4 p-3 bg-red-950/40 border border-red-900/30 rounded-xl text-red-400 text-sm">
          <strong>Error:</strong> {currentMessage || "An error occurred during analysis."}
        </div>
      )}
    </div>
  )
}
