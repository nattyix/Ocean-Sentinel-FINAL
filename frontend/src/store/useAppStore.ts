import { create } from 'zustand'

interface AppState {
  isSidebarCollapsed: boolean
  selectedStationId: string | null
  toggleSidebar: () => void
  selectStation: (stationId: string | null) => void
}

/**
 * Global UI state only (layout/selection). Server state — stations,
 * alerts, pillar scores — lives in TanStack Query, not here, to avoid
 * duplicating cache/loading/error handling across two systems.
 */
export const useAppStore = create<AppState>((set) => ({
  isSidebarCollapsed: false,
  selectedStationId: null,
  toggleSidebar: () => set((state) => ({ isSidebarCollapsed: !state.isSidebarCollapsed })),
  selectStation: (stationId) => set({ selectedStationId: stationId }),
}))
