import { useEffect, useState } from 'react'
import { Activity, Brain, HardDrive, Cpu, Zap, Server, TrendingUp, Layers } from 'lucide-react'
import { api } from '@/lib/api'
import { formatDate, cn } from '@/lib/utils'

function StatCard({ icon: Icon, label, value, sub, color }: {
  icon: any; label: string; value: string | number; sub?: string; color?: string
}) {
  return (
    <div className="stat-card group">
      <div className={cn('w-10 h-10 rounded-xl flex items-center justify-center mb-2', color || 'bg-primary/15')}>
        <Icon className={cn('w-5 h-5', color ? 'text-white' : 'text-primary')} />
      </div>
      <p className="text-2xl font-bold font-mono text-text-primary">{value}</p>
      <p className="text-xs text-text-secondary">{label}</p>
      {sub && <p className="text-[10px] text-text-muted font-mono mt-1">{sub}</p>}
    </div>
  )
}

export default function DashboardPage() {
  const [sys, setSys] = useState<any>(null)
  const [models, setModels] = useState<any[]>([])

  useEffect(() => {
    api.system().then(setSys).catch(() => {})
    api.models().then(setModels).catch(() => {})
  }, [])

  const activeModels = models.filter(m => m.kind === 'active')
  const archived = models.filter(m => m.kind === 'archived')

  return (
    <div className="page-enter space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gradient mb-1">Dashboard</h1>
        <p className="text-sm text-text-muted">AI Quant Platform overview</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={Brain} label="Active Models" value={sys?.active_models ?? '—'} color="bg-primary/20" />
        <StatCard icon={Layers} label="Archived Versions" value={sys?.archived_versions ?? '—'} color="bg-accent/20" />
        <StatCard icon={Cpu} label="GPU" value={sys?.gpu_name || 'N/A'} sub={sys?.gpu_available ? 'CUDA Available' : 'Not Available'} color={sys?.gpu_available ? 'bg-success/20' : 'bg-danger/20'} />
        <StatCard icon={HardDrive} label="Disk Free" value={`${sys?.disk_free_gb ?? '—'} GB`} color="bg-warning/20" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass p-6">
          <h2 className="text-sm font-semibold text-text-secondary mb-4 flex items-center gap-2">
            <Zap className="w-4 h-4 text-primary" /> Active Models
          </h2>
          {activeModels.length === 0 ? (
            <p className="text-sm text-text-muted">No active models</p>
          ) : (
            <div className="space-y-3">
              {activeModels.slice(0, 8).map(m => (
                <div key={m.display_id} className="flex items-center justify-between p-3 rounded-xl bg-surface-hover/50 hover:bg-surface-hover transition-colors">
                  <div className="flex items-center gap-3">
                    <span className="badge-info font-mono text-xs">{m.display_id}</span>
                    <span className="text-sm text-text-primary">{m.symbol}</span>
                    <span className="text-xs text-text-muted">{m.timeframe}</span>
                  </div>
                  <span className="text-[10px] text-text-muted font-mono">{m.scenario}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass p-6">
          <h2 className="text-sm font-semibold text-text-secondary mb-4 flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-accent" /> Recent Training
          </h2>
          {archived.length === 0 ? (
            <p className="text-sm text-text-muted">No archived versions</p>
          ) : (
            <div className="space-y-3">
              {archived.slice(0, 8).map(m => (
                <div key={m.display_id + m.status_file} className="flex items-center justify-between p-3 rounded-xl bg-surface-hover/50 hover:bg-surface-hover transition-colors">
                  <div className="flex items-center gap-3">
                    <span className="badge-warning font-mono text-xs">{m.display_id}</span>
                    <span className="text-sm text-text-primary">{m.symbol}</span>
                    <span className="text-xs text-text-muted">{m.timeframe}</span>
                  </div>
                  <span className="text-[10px] text-text-muted font-mono">{formatDate(m.trained_at)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="glass p-6">
        <h2 className="text-sm font-semibold text-text-secondary mb-4 flex items-center gap-2">
          <Server className="w-4 h-4 text-success" /> System Status
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { label: 'MT5 Connection', ok: sys?.mt5_connected },
            { label: 'WSL Bridge', ok: sys?.wsl_bridge },
            { label: 'GPU CUDA', ok: sys?.gpu_available },
            { label: 'Disk Space', ok: (sys?.disk_free_gb ?? 0) > 10 },
          ].map(({ label, ok }) => (
            <div key={label} className="flex items-center gap-3 p-3 rounded-xl bg-surface-hover/30">
              <div className={cn('w-2.5 h-2.5 rounded-full', ok ? 'bg-success shadow-[0_0_8px_rgba(52,211,153,0.5)]' : 'bg-danger shadow-[0_0_8px_rgba(248,113,113,0.5)]')} />
              <span className="text-sm text-text-secondary">{label}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
