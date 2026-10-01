import { Outlet } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import { TopStatusBar } from '@/components/layout/TopStatusBar'
import { ErrorBoundary } from '@/components/errors/ErrorBoundary'

/** Global application shell: sidebar + top status bar + routed content. */
export function AppLayout() {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-abyss-900">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <TopStatusBar />
        <main className="flex-1 overflow-y-auto p-6">
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </main>
      </div>
    </div>
  )
}
