import { useEffect, useState } from 'react'
import { Play, Square, Loader2, CheckCircle, XCircle, Terminal } from 'lucide-react'
import { api } from '@/lib/api'
import { useWebSocket, type WSMessage } from '@/hooks/useWebSocket'
import { cn } from '@/lib/utils'

export default function TrainingPage() {
  const [form, setForm] = useState({ symbol: 'XAUUSD', timeframe: 'M15', stack_family: 'mamba2_ssd_lab', training_start_date: '', training_end_date: '' })
  const [status, setStatus] = useState<any>(null)
  const [logs, setLogs] = useState<string[]>([])
  const { connected, messages } = useWebSocket()

  useEffect(() => { api.trainingStatus().then(setStatus).catch(() => {}) }, [])

  useEffect(() => {
    messages.forEach((msg: WSMessage) => {
      if (msg.type === 'log') setLogs(prev => [...prev.slice(-500), msg.message])
      if (msg.type === 'progress' || msg.type === 'status' || msg.type === 'complete' || msg.type === 'error') {
        api.trainingStatus().then(setStatus).catch(() => {})
      }
    })
  }, [messages])

  const handleStart = async () => {
    setLogs([])
    const body = { ...form, clean_retrain: true }
    if (!body.training_start_date) delete body.training_start_date
    if (!body.training_end_date) delete body.training_end_date
    const result = await api.startTraining(body)
    setStatus(result)
  }

  const handleStop = async () => {
    const result = await api.stopTraining()
    setStatus(result)
  }

  const isRunning = status?.status === 'running'

  return (
    <div className="page-enter space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gradient mb-1">Training</h1>
        <p className="text-sm text-text-muted">Configure and run model training</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 space-y-4">
          <div className="glass p-6 space-y-4">
            <h3 className="text-sm font-semibold text-text-secondary">Configuration</h3>
            <div>
              <label className="text-xs text-text-muted mb-1 block">Symbol</label>
              <select value={form.symbol} onChange={e => setForm(p => ({ ...p, symbol: e.target.value }))}
                className="input-field" disabled={isRunning}>
                {['XAUUSD', 'EURUSD', 'GBPUSD', 'USDJPY', 'BTCUSD', 'WTI', 'XAUEUR'].map(s =>
                  <option key={s} value={s}>{s}</option>
                )}
              </select>
            </div>
            <div>
              <label className="text-xs text-text-muted mb-1 block">Timeframe</label>
              <select value={form.timeframe} onChange={e => setForm(p => ({ ...p, timeframe: e.target.value }))}
                className="input-field" disabled={isRunning}>
                {['M5', 'M15', 'M30', 'H1', 'H4', 'D1'].map(t =>
                  <option key={t} value={t}>{t}</option>
                )}
              </select>
            </div>
            <div>
              <label className="text-xs text-text-muted mb-1 block">Stack Family</label>
              <select value={form.stack_family} onChange={e => setForm(p => ({ ...p, stack_family: e.target.value }))}
                className="input-field" disabled={isRunning}>
                {['mamba2_ssd_lab', 'next_gen', 'xlstm_chronos_lab'].map(f =>
                  <option key={f} value={f}>{f}</option>
                )}
              </select>
            </div>
            <div>
              <label className="text-xs text-text-muted mb-1 block">Start Date (optional)</label>
              <input type="date" value={form.training_start_date}
                onChange={e => setForm(p => ({ ...p, training_start_date: e.target.value }))}
                className="input-field" disabled={isRunning} />
            </div>
            <div>
              <label className="text-xs text-text-muted mb-1 block">End Date (optional)</label>
              <input type="date" value={form.training_end_date}
                onChange={e => setForm(p => ({ ...p, training_end_date: e.target.value }))}
                className="input-field" disabled={isRunning} />
            </div>
          </div>

          <div className="glass p-6">
            <h3 className="text-sm font-semibold text-text-secondary mb-3">Status</h3>
            <div className="flex items-center gap-2 mb-2">
              {isRunning ? (
                <><Loader2 className="w-4 h-4 text-primary animate-spin" /><span className="text-sm text-primary">Running</span></>
              ) : status?.status === 'completed' ? (
                <><CheckCircle className="w-4 h-4 text-success" /><span className="text-sm text-success">Completed</span></>
              ) : status?.status === 'failed' ? (
                <><XCircle className="w-4 h-4 text-danger" /><span className="text-sm text-danger">Failed</span></>
              ) : (
                <><span className="w-2.5 h-2.5 rounded-full bg-text-muted" /><span className="text-sm text-text-muted">Idle</span></>
              )}
            </div>
            {status?.progress_pct > 0 && (
              <div className="mt-2">
                <div className="h-1.5 bg-surface-hover rounded-full overflow-hidden">
                  <div className="h-full bg-gradient-to-r from-primary to-accent rounded-full transition-all duration-500"
                    style={{ width: `${status.progress_pct}%` }} />
                </div>
                <p className="text-xs text-text-muted mt-1 font-mono">{status.progress_pct.toFixed(0)}%</p>
              </div>
            )}
            {status?.current_step && <p className="text-xs text-text-muted mt-2 font-mono truncate">{status.current_step}</p>}
          </div>

          <div className="flex gap-3">
            {!isRunning ? (
              <button onClick={handleStart} className="btn-primary flex-1 flex items-center justify-center gap-2">
                <Play className="w-4 h-4" /> Start Training
              </button>
            ) : (
              <button onClick={handleStop} className="btn-danger flex-1 flex items-center justify-center gap-2">
                <Square className="w-4 h-4" /> Stop
              </button>
            )}
          </div>
        </div>

        <div className="lg:col-span-2 glass p-6">
          <div className="flex items-center gap-2 mb-4">
            <Terminal className="w-4 h-4 text-accent" />
            <h3 className="text-sm font-semibold text-text-secondary">Live Output</h3>
            {connected && <span className="badge-success text-[10px]">Live</span>}
          </div>
          <div className="bg-[#08080d] rounded-xl p-4 h-[50vh] overflow-y-auto font-mono text-xs leading-relaxed">
            {logs.length === 0 ? (
              <p className="text-text-muted">Waiting for training output...</p>
            ) : (
              logs.map((line, i) => (
                <div key={i} className={cn(
                  'py-0.5',
                  line.toLowerCase().includes('error') ? 'text-danger' :
                  line.toLowerCase().includes('warning') ? 'text-warning' :
                  line.toLowerCase().includes('epoch') ? 'text-accent' :
                  'text-text-secondary'
                )}>
                  {line}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
