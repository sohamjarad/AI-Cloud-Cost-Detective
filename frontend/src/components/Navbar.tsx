import React from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ShieldAlert, LogOut, History as HistoryIcon, LayoutDashboard } from 'lucide-react'

export default function Navbar() {
  const navigate = useNavigate()
  const token = localStorage.getItem('token')
  const email = localStorage.getItem('email') || 'User'

  const handleLogout = () => {
    localStorage.removeItem('token')
    localStorage.removeItem('email')
    navigate('/login')
  }

  return (
    <nav className="bg-[#1E293B]/80 backdrop-blur-md border-b border-slate-800 sticky top-0 z-50 px-6 py-4 flex items-center justify-between">
      <Link to="/" className="flex items-center space-x-2 text-cyan-400 font-bold text-xl hover:opacity-90 transition-opacity">
        <ShieldAlert className="w-6 h-6 text-cyan-400 animate-pulse" />
        <span>AI Cloud Cost Detective</span>
      </Link>
      
      {token && (
        <div className="flex items-center space-x-6">
          <Link to="/" className="flex items-center space-x-1 text-slate-300 hover:text-cyan-400 transition-colors text-sm font-medium">
            <LayoutDashboard className="w-4 h-4" />
            <span>Dashboard</span>
          </Link>
          <Link to="/history" className="flex items-center space-x-1 text-slate-300 hover:text-cyan-400 transition-colors text-sm font-medium">
            <HistoryIcon className="w-4 h-4" />
            <span>History</span>
          </Link>
          
          <div className="h-4 w-px bg-slate-800" />
          
          <span className="text-slate-400 text-sm">
            Logged in as <strong className="text-slate-200">{email}</strong>
          </span>
          <button
            onClick={handleLogout}
            className="flex items-center space-x-1 bg-red-950/40 text-red-400 hover:bg-red-900/60 border border-red-900/30 px-3 py-1.5 rounded-lg text-sm transition-all duration-200"
          >
            <LogOut className="w-4 h-4" />
            <span>Logout</span>
          </button>
        </div>
      )}
    </nav>
  )
}
