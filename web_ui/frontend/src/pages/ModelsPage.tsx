import { useEffect, useState } from 'react'
import { Brain, ChevronRight, Trash2, Box, Cpu, BarChart3 } from 'lucide-react'
import { api } from '@/lib/api'
import { formatDate, cn } from '@/lib/utils'

export default function ModelsPage() {
  const [models, setModels] = useState<any[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<any>(null)
  const [filter, setFilter] = useState<'all' | 'active' | 'archived'>('all')

  useEffect(() => {
    api.models().then(setModels).catch(() => {})
  }, [])

  useEffect(() => {
    if (selected) api.modelDetail(selected).then(setDetail).catch(() => {})
  }, [selected])

  const filtered = filter === 'all' ? models : models.filter(m => m.kind === filter)

  const handleDelete = async (id: string) => {
    if (!confirm(`Delete ${id}? This cannot be undone.`)) return
    await api.deleteModel(id)
    setModels(prev => prev.filter(m => m.display_id !== id))
    if (selected === id) { setSelected(null); setDetail(null) }
  }

  return (
    <div className="page-enter space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gradient mb-1">Models</h1>
          <p className="text-sm text-text-muted">Model registry and version management</p>
        </div>
        <div className="flex gap-2">
          {(['all', 'active', 'archived'] as const).map(f => (
            <button key={f} onClick={() => setFilter(f)}
              className={cn('px-3 py-1.5 rounded-lg text-xs font-medium transition-all',
                filter === f ? 'bg-primary/15 text-primary-hover' : 'text-text-muted hover:text-text-secondary')}>
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 glass p-4 max-h-[70vh] overflow-y-auto space-y-2">
          {filtered.map(m => (
            <div key={m.display_id + m.kind}
              onClick={() => setSelected(m.display_id)}
              className={cn(
                'flex items-center justify-between p-3 rounded-xl cursor-pointer transition-all duration-200',
                selected === m.display_id
                  ? 'bg-primary/10 glow-border'
                  : 'hover:bg-surface-hover'
              )}>
              <div className="flex items-center gap-3">
                <span className={cn('font-mono text-xs font-bold',
                  m.kind === 'active' ? 'text-success' : 'text-text-muted')}>{m.display_id}</span>
                <div>
                  <p className="text-sm text-text-primary">{m.symbol} <span className="text-text-muted">{m.timeframe}</span></p>
                  <p className="text-[10px] text-text-muted font-mono truncate max-w-[180px]">{m.scenario}</p>
                </div>
              </div>
              <ChevronRight className="w-4 h-4 text-text-muted" />
            </div>
          ))}
          {filtered.length === 0 && <p className="text-sm text-text-muted text-center py-8">No models found</p>}
        </div>

        <div className="lg:col-span-2">
          {!detail ? (
            <div className="glass p-12 flex flex-col items-center justify-center text-center">
              <Brain className="w-12 h-12 text-text-muted mb-4" />
              <p className="text-text-muted">Select a model to view details</p>
            </div>
          ) : (
            <div className="space-y-4 animate-fade-in">
              <div className="glass p-6 flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-3 mb-2">
                    <span className="text-lg font-bold font-mono text-primary">{detail.display_id}</span>
                    <span className={detail.status === 'trained' ? 'badge-success' : 'badge-danger'}>{detail.status}</span>
                  </div>
                  <p className="text-sm text-text-secondary">{detail.symbol} • {detail.timeframe} • {detail.stack_family}</p>
                  <p className="text-xs text-text-muted mt-1">{detail.scenario} • {formatDate(detail.trained_at)}</p>
                  {detail.duration_human && <p className="text-xs text-text-muted">Duration: {detail.duration_human}</p>}
                </div>
                <button onClick={() => handleDelete(detail.display_id)} className="btn-danger flex items-center gap-2 text-xs">
                  <Trash2 className="w-3.5 h-3.5" /> Delete
                </button>
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div className="stat-card">
                  <Box className="w-5 h-5 text-primary mb-1" />
                  <p className="text-xl font-bold font-mono">{Object.keys(detail.artifacts || {}).length}</p>
                  <p className="text-xs text-text-muted">Artifacts</p>
                </div>
                <div className="stat-card">
                  <Cpu className="w-5 h-5 text-accent mb-1" />
                  <p className="text-xl font-bold font-mono">{detail.sample_count || '—'}</p>
                  <p className="text-xs text-text-muted">Samples</p>
                </div>
                <div className="stat-card">
                  <BarChart3 className="w-5 h-5 text-success mb-1" />
                  <p className="text-xl font-bold font-mono">{detail.feature_count || '—'}</p>
                  <p className="text-xs text-text-muted">Features</p>
                </div>
              </div>

              {detail.components?.length > 0 && (
                <div className="glass p-6">
                  <h3 className="text-sm font-semibold text-text-secondary mb-3">Components</h3>
                  <div className="space-y-2">
                    {detail.components.map((c: any, i: number) => (
                      <div key={i} className="flex items-center justify-between p-3 rounded-xl bg-surface-hover/30">
                        <div className="flex items-center gap-3">
                          <div className={cn('w-2 h-2 rounded-full',
                            c.status === 'trained' ? 'bg-success' :
                            c.status === 'ready' ? 'bg-primary' :
                            c.status === 'quality_failed' ? 'bg-warning' : 'bg-danger'
                          )} />
                          <span className="text-sm text-text-primary">{c.component}</span>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className="text-xs text-text-muted">{c.sample_count ? `${c.sample_count} samples` : ''}</span>
                          <span className={cn('text-xs', c.status === 'trained' ? 'text-success' : c.status === 'ready' ? 'text-primary' : 'text-warning')}>
                            {c.status}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
