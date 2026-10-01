import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { apiClient } from '@/lib/apiClient'
import type { SystemStatus } from '@/types/domain'

export function LandingPage() {
  const navigate = useNavigate()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['system-status'],
    queryFn: () => apiClient.get<SystemStatus>('/api/v1/health'),
    refetchInterval: 30_000,
  })

  const systemStatus = isError
    ? { color: 'bg-critical-500', shadow: '', label: 'SYSTEM OFFLINE' }
    : isLoading
      ? { color: 'bg-mist-500', shadow: '', label: 'CONNECTING\u2026' }
      : data?.status === 'operational'
        ? {
            color: 'bg-signal-500',
            shadow: 'shadow-[0_0_8px_rgba(31,225,196,0.6)]',
            label: 'SYSTEM OPERATIONAL',
          }
        : data?.status === 'degraded'
          ? {
              color: 'bg-warning-500',
              shadow: 'shadow-[0_0_8px_rgba(245,158,11,0.5)]',
              label: 'SYSTEM DEGRADED',
            }
          : {
              color: 'bg-critical-500',
              shadow: 'shadow-[0_0_8px_rgba(239,68,68,0.5)]',
              label: 'SYSTEM OFFLINE',
            }

  return (
    <div className="relative flex h-screen w-screen overflow-hidden bg-abyss-950">
      {/* Background image — full viewport */}
      <img
        src="/ocean.png"
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full object-cover"
      />

      {/* Subtle vignette for text readability */}
      <div className="absolute inset-0 bg-gradient-to-r from-abyss-950/80 via-abyss-950/20 to-transparent pointer-events-none" />

      {/* Content — left aligned to avoid overlapping the ship */}
      <div className="relative z-10 flex flex-col justify-center px-8 sm:px-12 md:px-16 lg:px-20 max-w-2xl">
        {/* System title */}
        <p className="font-mono text-[10px] sm:text-xs font-medium uppercase tracking-[0.35em] text-signal-500/50 mb-4">
          OCEAN SENTINEL
        </p>

        {/* Headline */}
        <h1 className="text-3xl sm:text-4xl md:text-5xl lg:text-6xl font-bold leading-tight tracking-wide text-white mb-2">
          DETECT THE ANOMALY
        </h1>
        <h1 className="text-3xl sm:text-4xl md:text-5xl lg:text-6xl font-bold leading-tight tracking-wide text-signal-400 mb-6">
          BEFORE IT BECOMES A THREAT.
        </h1>

        {/* System status */}
        <div className="flex items-center gap-2.5 mb-6">
          <span className="relative flex h-2.5 w-2.5">
            {systemStatus.color === 'bg-signal-500' && (
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full opacity-40 bg-signal-500" />
            )}
            <span
              className={`relative inline-flex h-2.5 w-2.5 rounded-full ${systemStatus.color} ${systemStatus.shadow}`}
            />
          </span>
          <span className="text-xs font-semibold uppercase tracking-widest text-mist-300">
            {systemStatus.label}
          </span>
        </div>

        {/* Enter button */}
        <button
          type="button"
          onClick={() => navigate('/watch')}
          className="group relative w-fit cursor-pointer rounded border border-signal-500/30 bg-signal-500/[0.06] px-10 py-3.5 text-sm font-semibold uppercase tracking-[0.2em] text-signal-400 transition-all duration-300 hover:border-signal-400/60 hover:bg-signal-500/15 hover:text-white hover:shadow-[0_0_32px_rgba(31,225,196,0.15)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal-400/60"
        >
          <span className="relative z-10">ENTER OPERATIONS</span>
          <span className="absolute top-0 left-0 w-2.5 h-2.5 border-t border-l border-signal-500/50 transition-colors duration-300 group-hover:border-signal-400/80" />
          <span className="absolute top-0 right-0 w-2.5 h-2.5 border-t border-r border-signal-500/50 transition-colors duration-300 group-hover:border-signal-400/80" />
          <span className="absolute bottom-0 left-0 w-2.5 h-2.5 border-b border-l border-signal-500/50 transition-colors duration-300 group-hover:border-signal-400/80" />
          <span className="absolute bottom-0 right-0 w-2.5 h-2.5 border-b border-r border-signal-500/50 transition-colors duration-300 group-hover:border-signal-400/80" />
        </button>
      </div>

      {/* Bottom brand mark */}
      <p className="absolute bottom-5 sm:bottom-6 z-10 text-[10px] font-semibold uppercase tracking-[0.2em] text-mist-600/40">
        Ocean Sentinel
      </p>
    </div>
  )
}
