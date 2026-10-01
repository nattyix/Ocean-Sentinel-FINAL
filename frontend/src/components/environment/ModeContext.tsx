/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useState, useCallback, type ReactNode } from 'react'

type Mode = 'hardware' | 'simulation'

interface ModeState {
  mode: Mode
  toggleMode: () => void
}

const ModeContext = createContext<ModeState>({
  mode: 'hardware',
  toggleMode: () => {},
})

export function ModeProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<Mode>('hardware')
  const toggleMode = useCallback(() => {
    setMode((m) => (m === 'hardware' ? 'simulation' : 'hardware'))
  }, [])
  return <ModeContext.Provider value={{ mode, toggleMode }}>{children}</ModeContext.Provider>
}

export function useMode() {
  return useContext(ModeContext)
}
