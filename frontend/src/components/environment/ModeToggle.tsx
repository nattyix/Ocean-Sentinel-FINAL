import { useMode } from './ModeContext'

export function ModeToggle() {
  const { mode, toggleMode } = useMode()

  return (
    <button
      onClick={toggleMode}
      className="flex items-center gap-2 rounded-lg border px-3 py-1.5 transition-colors"
      style={{
        borderColor: mode === 'hardware' ? 'rgba(31, 225, 196, 0.3)' : 'rgba(251, 191, 36, 0.3)',
        backgroundColor:
          mode === 'hardware' ? 'rgba(31, 225, 196, 0.08)' : 'rgba(251, 191, 36, 0.08)',
      }}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{
          backgroundColor: mode === 'hardware' ? '#1fe1c4' : '#f59e0b',
        }}
      />
      <span
        className="text-[10px] font-bold uppercase tracking-widest"
        style={{
          color: mode === 'hardware' ? '#5eead4' : '#fbbf24',
        }}
      >
        {mode === 'hardware' ? 'Real Hardware' : 'Simulation'}
      </span>
    </button>
  )
}
