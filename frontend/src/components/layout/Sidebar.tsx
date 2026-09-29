import { NavLink } from 'react-router-dom'
import { motion } from 'framer-motion'
import { cn } from '@/lib/cn'
import { useAppStore } from '@/store/useAppStore'

interface NavItem {
  to: string
  label: string
  icon: string
}

const NAV_ITEMS: NavItem[] = [
  { to: '/watch', label: 'The Watch', icon: '◎' },
  { to: '/mission-control', label: 'Mission Control', icon: '🛰' },
  { to: '/fusion', label: 'Fusion Intelligence', icon: '⬢' },
  { to: '/hardware', label: 'Vessel Telemetry', icon: '◉' },
  { to: '/stations', label: 'Stations', icon: '⬡' },
  { to: '/sentinel-log', label: 'Sentinel Log', icon: '☰' },
  { to: '/model-insights', label: 'Model Insights', icon: '⌁' },
]

// Sprint 2 dataset-inspection pages — temporary, for pipeline verification only,
// not final UI. Kept in a visually distinct group so they read as "debug tools"
// rather than permanent product navigation.
const DATA_INSPECTION_NAV_ITEMS: NavItem[] = [
  { to: '/data/wave', label: 'Wave Data', icon: '〜' },
  { to: '/data/geomagnetic', label: 'Geomagnetic Data', icon: '☉' },
  { to: '/data/communication', label: 'Comm Data', icon: '⇢' },
  { to: '/data/images', label: 'Image Gallery', icon: '▦' },
  { to: '/data/quality', label: 'Data Quality', icon: '✓' },
]

// Sprint 3 AI testing pages — temporary, for model verification only, not final UI.
const AI_TESTING_NAV_ITEMS: NavItem[] = [
  { to: '/ai/wave', label: 'Wave AI', icon: '〜' },
  { to: '/ai/geomagnetic', label: 'Geomagnetic AI', icon: '☉' },
  { to: '/ai/communication', label: 'Communication AI', icon: '⇢' },
  { to: '/ai/cv', label: 'Computer Vision AI', icon: '▦' },
  { to: '/ai/performance', label: 'AI Performance', icon: '⌁' },
]

/** Primary navigation sidebar, collapsible via the global app store. */
export function Sidebar() {
  const isCollapsed = useAppStore((state) => state.isSidebarCollapsed)
  const toggleSidebar = useAppStore((state) => state.toggleSidebar)

  return (
    <motion.aside
      animate={{ width: isCollapsed ? 72 : 224 }}
      transition={{ duration: 0.25, ease: 'easeInOut' }}
      className="glass-panel flex h-full flex-col border-r border-abyss-600/40 py-4"
    >
      <div className="flex shrink-0 items-center justify-between px-4">
        {!isCollapsed && (
          <span className="text-sm font-semibold tracking-wide text-white">Ocean Sentinel</span>
        )}
        <button
          type="button"
          onClick={toggleSidebar}
          aria-label="Toggle sidebar"
          className="text-mist-500 transition-colors hover:text-signal-400"
        >
          {isCollapsed ? '»' : '«'}
        </button>
      </div>

      <div className="mt-8 flex-1 overflow-y-auto px-2 pb-4">
        <nav className="flex flex-col gap-1">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors',
                  isActive
                    ? 'bg-signal-500/10 text-signal-400'
                    : 'text-mist-400 hover:bg-abyss-700/60 hover:text-white',
                )
              }
            >
              <span aria-hidden="true" className="text-base">
                {item.icon}
              </span>
              {!isCollapsed && <span>{item.label}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="mt-6">
          {!isCollapsed && (
            <p className="px-3 pb-2 text-[10px] uppercase tracking-widest text-mist-600">
              Data Inspection (Sprint 2)
            </p>
          )}
          <nav className="flex flex-col gap-1">
            {DATA_INSPECTION_NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2 text-xs transition-colors',
                    isActive
                      ? 'bg-signal-500/10 text-signal-400'
                      : 'text-mist-500 hover:bg-abyss-700/60 hover:text-white',
                  )
                }
              >
                <span aria-hidden="true">{item.icon}</span>
                {!isCollapsed && <span>{item.label}</span>}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="mt-6">
          {!isCollapsed && (
            <p className="px-3 pb-2 text-[10px] uppercase tracking-widest text-mist-600">
              AI Testing (Sprint 3)
            </p>
          )}
          <nav className="flex flex-col gap-1">
            {AI_TESTING_NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2 text-xs transition-colors',
                    isActive
                      ? 'bg-signal-500/10 text-signal-400'
                      : 'text-mist-500 hover:bg-abyss-700/60 hover:text-white',
                  )
                }
              >
                <span aria-hidden="true">{item.icon}</span>
                {!isCollapsed && <span>{item.label}</span>}
              </NavLink>
            ))}
          </nav>
        </div>
      </div>
    </motion.aside>
  )
}
