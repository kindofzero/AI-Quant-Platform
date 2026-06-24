import { useEffect, useRef, useCallback, useState } from 'react'

type WSType = 'log' | 'progress' | 'status' | 'error' | 'complete' | 'pong'

export interface WSMessage {
  type: WSType
  message: string
  payload: Record<string, any>
  timestamp: string
}

export function useWebSocket(onMessage?: (msg: WSMessage) => void) {
  const wsRef = useRef<WebSocket | null>(null)
  const [connected, setConnected] = useState(false)
  const [messages, setMessages] = useState<WSMessage[]>([])
  const intervalRef = useRef<any>(null)

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    const ws = new WebSocket(`${protocol}//${host}/ws`)
    wsRef.current = ws

    ws.onopen = () => {
      setConnected(true)
      intervalRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send('ping')
      }, 30000)
    }

    ws.onmessage = (e) => {
      try {
        const msg: WSMessage = JSON.parse(e.data)
        if (msg.type === 'pong') return
        setMessages(prev => [...prev.slice(-199), msg])
        onMessage?.(msg)
      } catch {}
    }

    ws.onclose = () => {
      setConnected(false)
      if (intervalRef.current) clearInterval(intervalRef.current)
      setTimeout(connect, 3000)
    }

    ws.onerror = () => ws.close()
  }, [onMessage])

  useEffect(() => {
    connect()
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
      wsRef.current?.close()
    }
  }, [connect])

  return { connected, messages }
}
