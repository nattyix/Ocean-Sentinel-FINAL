/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useContext,
  useState,
  useCallback,
  useMemo,
  useEffect,
  useRef,
  type ReactNode,
} from 'react'
import type { Vec2, HazardZone, RiskLevel, NavigationResult } from '@/lib/navWorld'
import type { HazardPreset } from '@/lib/hazardPresets'
import { HAZARD_SCENARIOS } from '@/lib/hazardPresets'
import { evaluateNavigation, shouldAlert, riskVoiceMessage } from '@/lib/riskCalculation'
import { speak } from '@/hooks/useVoiceAlerts'

interface SimState {
  preset: HazardPreset
  obstacles: HazardZone[]
  destination: Vec2
  navigation: NavigationResult
  previousRisk: RiskLevel
  setPreset: (p: HazardPreset, voiceAlreadyAnnounced?: boolean) => void
  reset: () => void
  updateHeading: (headingDeg: number) => void
}

const SimContext = createContext<SimState | null>(null)

const VESSEL_POS: Vec2 = { x: 0, y: 0 }

export function SimProvider({ children }: { children: ReactNode }) {
  const [preset, setPresetState] = useState<HazardPreset>('none')
  const [headingDeg, setHeadingDeg] = useState(0)
  const [previousRisk, setPreviousRisk] = useState<RiskLevel>('SAFE')
  const prevRiskRef = useRef(previousRisk)
  const suppressNextTransitionVoiceRef = useRef(false)

  const scenario = HAZARD_SCENARIOS[preset]
  const obstacles = scenario.obstacles
  const destination = scenario.destination

  const navigation = useMemo(
    () => evaluateNavigation(VESSEL_POS, headingDeg, obstacles, destination),
    [headingDeg, obstacles, destination],
  )

  const setPreset = useCallback(
    (p: HazardPreset, voiceAlreadyAnnounced = false) => {
      const nextScenario = HAZARD_SCENARIOS[p]
      const nextNavigation = evaluateNavigation(
        VESSEL_POS,
        headingDeg,
        nextScenario.obstacles,
        nextScenario.destination,
      )
      suppressNextTransitionVoiceRef.current =
        voiceAlreadyAnnounced && shouldAlert(prevRiskRef.current, nextNavigation.risk)
      setPresetState(p)
      setPreviousRisk('SAFE')
    },
    [headingDeg],
  )

  const reset = useCallback(() => {
    suppressNextTransitionVoiceRef.current = false
    setPresetState('none')
    setPreviousRisk('SAFE')
  }, [])

  const updateHeading = useCallback((h: number) => {
    setHeadingDeg(h)
  }, [])

  // Voice alerts on risk transitions — must be in useEffect to avoid render loops
  useEffect(() => {
    const prev = prevRiskRef.current
    const next = navigation.risk
    if (shouldAlert(prev, next)) {
      setPreviousRisk(next)
      prevRiskRef.current = next
      const msg = riskVoiceMessage(next, navigation.routeClearance)
      const alreadyAnnouncedByClick = suppressNextTransitionVoiceRef.current
      suppressNextTransitionVoiceRef.current = false
      if (msg && !alreadyAnnouncedByClick) speak(msg)
    }
  }, [navigation.risk, navigation.routeClearance])

  const value: SimState = useMemo(
    () => ({
      preset,
      obstacles,
      destination,
      navigation,
      previousRisk,
      setPreset,
      reset,
      updateHeading,
    }),
    [preset, obstacles, destination, navigation, previousRisk, setPreset, reset, updateHeading],
  )

  return <SimContext.Provider value={value}>{children}</SimContext.Provider>
}

export function useSim(): SimState {
  const ctx = useContext(SimContext)
  if (!ctx) throw new Error('useSim must be used within SimProvider')
  return ctx
}
