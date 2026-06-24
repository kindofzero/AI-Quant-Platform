import { useEffect, useState } from 'react'
import { ScrollText, RefreshCw, FileText } from 'lucide-react'
import { api } from '@/lib/api'
import { cn } from '@/lib/utils'

export default function LogsPage() {
  const [files, setFiles] = useState<any[]>([])
  const [selected, setSelected] = useState<string>('')
  const [content, setContent] = useState<string>('')
  const [loading, setLoading] = useState(false)

  useEffect(() => { api.logs().then(setFiles).catch(() => {}) }, [])

  useEffect(() => {
    if (!selected) { setContent(''); return }
    setLoading(true)
    api.logContent(selected, 300).then(r => setContent(r.content)).finally(() => setLoading(false))
  }, [selected])

  return (
    <div className="page-enter space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gradient mb-1">Logs</h1>
          <p className="text-sm text-text-muted">System and training log files</p>
        </div>
        <button onClick={() => api.logs().then(setFiles)} className="btn-ghost flex items-center gap-2 text-xs">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-1 glass p-4 max-h-[70vh] overflow-y-auto space-y-1">
          {files.map(f => (
            <div key={f.name} onClick={() => setSelected(f.name)}
              className={cn('flex items-center gap-2 p-2.5 rounded-lg cursor-pointer transition-all text-xs',
                selected === f.name ? 'bg-primary/10 text-primary-hover' : 'text-text-secondary hover:bg-surface-hover')}>
              <FileText className="w-3.5 h-3.5 shrink-0" />
              <div className="min-w-0">
                <p className="truncate font-mono">{f.name}</p>
                <p className="text-text-muted text-[10px]">{f.size_kb} KB</p>
              </div>
            </div>
          ))}
          {files.length === 0 && <p className="text-sm text-text-muted text-center py-8">No log files</p>}
        </div>

        <div className="lg:col-span-3 glass p-6">
          {selected ? (
            <>
              <div className="flex items-center gap-2 mb-4">
                <ScrollText className="w-4 h-4 text-accent" />
                <span className="text-sm font-mono text-text-secondary">{selected}</span>
              </div>
              <pre className="bg-[#08080d] rounded-xl p-4 h-[60vh] overflow-y-auto font-mono text-xs leading-relaxed text-text-secondary whitespace-pre-wrap">
                {loading ? 'Loading...' : content || 'Empty log file'}
              </pre>
            </>
          ) : (
            <div className="flex flex-col items-center justify-center h-[60vh] text-center">
              <ScrollText className="w-12 h-12 text-text-muted mb-4" />
              <p className="text-text-muted">Select a log file to view</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
