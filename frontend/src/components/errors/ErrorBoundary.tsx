import { Component, type ErrorInfo, type ReactNode } from 'react'

interface ErrorBoundaryProps {
  children: ReactNode
  fallback?: (error: Error, reset: () => void) => ReactNode
}

interface ErrorBoundaryState {
  error: Error | null
}

/**
 * Top-level error boundary. Catches render-time exceptions in the
 * dashboard shell so a single failing panel doesn't blank the whole app.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    // Surfaced to the browser console until a remote logging sink (e.g. Sentry)
    // is wired up in a later sprint.
    console.error('Ocean Sentinel UI error boundary caught:', error, info.componentStack)
  }

  private reset = (): void => this.setState({ error: null })

  render(): ReactNode {
    const { error } = this.state
    const { children, fallback } = this.props

    if (error) {
      if (fallback) return fallback(error, this.reset)

      return (
        <div className="flex h-full w-full flex-col items-center justify-center gap-4 bg-abyss-900 p-8 text-center">
          <p className="text-sm font-semibold uppercase tracking-widest text-critical-400">
            Panel Failure
          </p>
          <p className="max-w-md text-sm text-mist-400">{error.message}</p>
          <button
            type="button"
            onClick={this.reset}
            className="rounded-md border border-signal-500/40 px-4 py-2 text-xs uppercase tracking-wider text-signal-400 transition-colors hover:bg-signal-500/10"
          >
            Retry
          </button>
        </div>
      )
    }

    return children
  }
}
