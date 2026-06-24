import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, Brain, Play, ScrollText, Settings,
  Activity, Circle
} from 'lucide-react'
import { cn } from '@/lib/utils'

const nav = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/models', icon: Brain, label: 'Models' },
  { to: '/training', icon: Play, label: 'Training' },
  { to: '/logs', icon: ScrollText, label: 'Logs' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

export function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 bottom-0 w-64 glass border-r border-border z-40 flex flex-col">
      <div className="p-6 flex items-center gap-3">
        <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-primary to-accent flex items-center justify-center">
          <Activity className="w-5 h-5 text-white" />
        </div>
        <div>
          <h1 className="text-sm font-bold text-gradient">AI Quant</h1>
          <p className="text-[10px] text-text-muted font-mono">Platform v1.0</p>
        </div>
      </div>

      <nav className="flex-1 px-3 py-2 space-y-1">
        {nav.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm font-medium transition-all duration-200',
                isActive
                  ? 'bg-primary/15 text-primary-hover glow-border'
                  : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
              )
            }
          >
            <Icon className="w-4 h-4" />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="p-4 mx-3 mb-4 glass rounded-xl">
        <div className="flex items-center gap-2 mb-1">
          <Circle className="w-2 h-2 fill-success text-success" />
          <span className="text-xs text-text-secondary">System Online</span>
        </div>
        <p className="text-[10px] text-text-muted font-mono">RTX 3090 • WSL2</p>
      </div>
    </aside>
  )
}
