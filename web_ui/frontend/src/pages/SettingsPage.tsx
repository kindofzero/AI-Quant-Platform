import { useEffect, useState } from 'react'
import { Settings, Save, Info } from 'lucide-react'
import { api } from '@/lib/api'

export default function SettingsPage() {
  const [sys, setSys] = useState<any>(null)

  useEffect(() => { api.system().then(setSys).catch(() => {}) }, [])

  return (
    <div className="page-enter space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gradient mb-1">Settings</h1>
        <p className="text-sm text-text-muted">System configuration and information</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass p-6 space-y-4">
          <h3 className="text-sm font-semibold text-text-secondary flex items-center gap-2">
            <Settings className="w-4 h-4" /> System Info
          </h3>
          <div className="space-y-3">
            {sys && Object.entries({
              'GPU': sys.gpu_name,
              'CUDA': sys.gpu_available ? 'Available' : 'Not Available',
              'Disk Free': `${sys.disk_free_gb} GB`,
              'WSL Bridge': sys.wsl_bridge ? 'Connected' : 'Not Connected',
              'Active Models': sys.active_models,
              'Archived Versions': sys.archived_versions,
            }).map(([k, v]) => (
              <div key={k} className="flex items-center justify-between p-3 rounded-xl bg-surface-hover/30">
                <span className="text-sm text-text-secondary">{k}</span>
                <span className="text-sm font-mono text-text-primary">{String(v)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="glass p-6 space-y-4">
          <h3 className="text-sm font-semibold text-text-secondary flex items-center gap-2">
            <Info className="w-4 h-4" /> About
          </h3>
          <div className="space-y-3 text-sm text-text-secondary">
            <p>AI Quant Platform Web UI v1.0</p>
            <p>Backend: FastAPI at port 8899</p>
            <p>Frontend: React + Vite at port 3000</p>
            <p className="text-xs text-text-muted mt-4">
              This web interface communicates with the existing Python backend
              through a read-only adapter layer. No existing files are modified.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
