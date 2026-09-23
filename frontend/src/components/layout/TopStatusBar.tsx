import { useQuery } from '@tanstack/react-query'
import { cn } from '@/lib/cn'
import { apiClient } from '@/lib/apiClient'
import type { SystemStatus } from '@/types/domain'

const statusDotClass: Record<SystemStatus['status'], string> = {
  operational: 'bg-signal-400',
  degraded: 'bg-warning-400',
  offline: 'bg-critical-400',
}

/** Top status bar showing backend connectivity and API version. */
export function TopStatusBar() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['system-status'],
    queryFn: () => apiClient.get<SystemStatus>('/api/v1/health'),
    refetchInterval: 30_000,
  })

  const status: SystemStatus['status'] = isError ? 'offline' : (data?.status ?? 'degraded')

  return (
    <header className="glass-panel flex h-14 items-center justify-between border-b border-abyss-600/40 px-6">
      <div className="flex items-center gap-3">
        <span className={cn('h-2 w-2 rounded-full', statusDotClass[status])} aria-hidden="true" />
        <span className="text-xs uppercase tracking-widest text-mist-400">
          {isLoading ? 'Connecting…' : status}
        </span>
      </div>
      <div className="flex items-center gap-6 text-xs text-mist-500">
        {data?.apiVersion && <span>API {data.apiVersion}</span>}
        <span>{new Date().toUTCString()}</span>
      </div>
    </header>
  )
}
