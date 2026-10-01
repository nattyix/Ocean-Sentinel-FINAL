/* ------------------------------------------------------------------ */
/*  Hazard presets — controlled simulation scenarios for Step 3.       */
/*  These define obstacle positions relative to the vessel at origin. */
/*  All coordinates in meters. The vessel faces +Y (north) at 0°.     */
/* ------------------------------------------------------------------ */

import type { HazardZone } from './navWorld'

export type HazardPreset = 'none' | 'ahead' | 'left' | 'right' | 'multiple'

export interface HazardScenario {
  id: HazardPreset
  label: string
  obstacles: HazardZone[]
  destination: { x: number; y: number }
}

const DESTINATION = { x: 0, y: 800 }

export const HAZARD_SCENARIOS: Record<HazardPreset, HazardScenario> = {
  none: {
    id: 'none',
    label: 'Normal',
    obstacles: [],
    destination: DESTINATION,
  },
  ahead: {
    id: 'ahead',
    label: 'Obstacle Ahead',
    obstacles: [
      { id: 'rock-ahead', center: { x: 0, y: 350 }, radius: 60, label: 'Submerged Rock' },
    ],
    destination: DESTINATION,
  },
  left: {
    id: 'left',
    label: 'Obstacle Left',
    obstacles: [
      { id: 'rock-left', center: { x: -180, y: 300 }, radius: 60, label: 'Submerged Rock' },
    ],
    destination: DESTINATION,
  },
  right: {
    id: 'right',
    label: 'Obstacle Right',
    obstacles: [
      { id: 'rock-right', center: { x: 180, y: 300 }, radius: 60, label: 'Submerged Rock' },
    ],
    destination: DESTINATION,
  },
  multiple: {
    id: 'multiple',
    label: 'Multiple Obstacles',
    obstacles: [
      { id: 'rock-m1', center: { x: -120, y: 280 }, radius: 55, label: 'Reef West' },
      { id: 'rock-m2', center: { x: 80, y: 340 }, radius: 50, label: 'Reef East' },
      { id: 'rock-m3', center: { x: -30, y: 420 }, radius: 45, label: 'Rock Center' },
    ],
    destination: DESTINATION,
  },
}

export const HAZARD_PRESET_LIST: HazardPreset[] = ['none', 'ahead', 'left', 'right', 'multiple']
