const BASE = '/api'

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...opts?.headers },
    ...opts,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  system: () => request<any>('/system'),
  models: (kind?: string) => request<any[]>(`/models${kind ? `?kind=${kind}` : ''}`),
  modelDetail: (id: string) => request<any>(`/models/${id}`),
  modelComponents: (id: string) => request<any[]>(`/models/${id}/components`),
  deleteModel: (id: string) => request<any>(`/models/${id}`, { method: 'DELETE' }),
  logs: () => request<any[]>('/logs'),
  logContent: (name: string, lines?: number) => request<{ content: string }>(`/logs/${name}${lines ? `?lines=${lines}` : ''}`),
  startTraining: (body: any) => request<any>('/training/start', { method: 'POST', body: JSON.stringify(body) }),
  stopTraining: () => request<any>('/training/stop', { method: 'POST' }),
  trainingStatus: () => request<any>('/training/status'),
}
