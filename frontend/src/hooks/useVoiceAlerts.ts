import { useEffect, useRef } from 'react'
import type { CommandOut, HardwareCommand } from '@/types/hardware'

export const VOICE_MESSAGES: Record<HardwareCommand, string> = {
  SAFE: 'Ocean Sentinel: Conditions are safe. Vessel operation is normal.',
  WARNING: 'Ocean Sentinel: Moderate risk detected. Please proceed with caution.',
  CRITICAL: 'Alert: Critical maritime risk detected. Immediate caution required.',
}

/** Voice messages for real-time communication / packet-loss events. */
export const COMM_MESSAGES = {
  DEGRADED: 'Ocean Sentinel: Communication degradation detected. Packet loss is increasing.',
  POOR: 'Ocean Sentinel: Communication quality critical. Packet loss is severe.',
  LOST: 'Ocean Sentinel: Communication link lost. Telemetry packets are no longer being received.',
  RESTORED: 'Ocean Sentinel: Communication link restored. Telemetry is live.',
} as const

export type CommVoiceState = 'normal' | 'degraded' | 'poor' | 'disconnected'

const PIPER_URL = '/piper/speak'
const PIPER_HEALTH = '/piper/health'

let piperAvailable: boolean | null = null
let piperLastChecked = 0
const PIPER_RETRY_INTERVAL_MS = 10_000
let activeSpeakController: AbortController | null = null
let activeAudio: HTMLAudioElement | null = null
let activeAudioUrl: string | null = null
let speakRequestId = 0

function cancelCurrentSpeech(): void {
  activeSpeakController?.abort()
  activeSpeakController = null
  if (activeAudio) {
    activeAudio.onended = null
    activeAudio.onerror = null
    activeAudio.pause()
    activeAudio.currentTime = 0
    activeAudio = null
  }
  if (activeAudioUrl) {
    URL.revokeObjectURL(activeAudioUrl)
    activeAudioUrl = null
  }
}

async function checkPiperAvailable(signal: AbortSignal): Promise<boolean> {
  const now = Date.now()
  if (piperAvailable !== null && now - piperLastChecked < PIPER_RETRY_INTERVAL_MS) {
    return piperAvailable
  }
  piperLastChecked = now
  try {
    const res = await fetch(PIPER_HEALTH, {
      method: 'GET',
      signal: AbortSignal.any([signal, AbortSignal.timeout(3000)]),
    })
    piperAvailable = res.ok
  } catch {
    if (!signal.aborted) piperAvailable = false
  }
  return piperAvailable ?? false
}

function playWavBlob(blob: Blob, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    activeAudio = audio
    activeAudioUrl = url

    const cleanup = () => {
      signal.removeEventListener('abort', onAbort)
      if (activeAudio === audio) activeAudio = null
      if (activeAudioUrl === url) activeAudioUrl = null
      URL.revokeObjectURL(url)
    }
    const onAbort = () => {
      audio.pause()
      audio.currentTime = 0
      cleanup()
      resolve()
    }
    audio.onended = () => {
      cleanup()
      resolve()
    }
    audio.onerror = (e) => {
      cleanup()
      reject(e)
    }
    signal.addEventListener('abort', onAbort, { once: true })
    if (signal.aborted) {
      onAbort()
      return
    }
    audio.play().catch((error) => {
      cleanup()
      reject(error)
    })
  })
}

async function speakViaPiper(text: string, signal: AbortSignal): Promise<boolean> {
  const available = await checkPiperAvailable(signal)
  if (!available || signal.aborted) return false

  try {
    const res = await fetch(PIPER_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
      signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
    })
    if (!res.ok) {
      piperAvailable = false
      return false
    }
    // Server responded — mark it available (audio playback is a separate concern)
    piperAvailable = true
    piperLastChecked = Date.now()
    const blob = await res.blob()
    // Play audio — if this fails (e.g. browser autoplay policy), the server
    // is still considered available; only the playback is skipped.
    try {
      await playWavBlob(blob, signal)
    } catch {
      // Autoplay blocked or decode error — not a server issue
    }
    return true
  } catch {
    if (!signal.aborted) piperAvailable = false
    return false
  }
}

export function speak(text: string) {
  cancelCurrentSpeech()
  const requestId = ++speakRequestId
  const controller = new AbortController()
  activeSpeakController = controller

  void speakViaPiper(text, controller.signal)
    .then((used) => {
      if (requestId !== speakRequestId) return
      if (!used) {
        console.warn(
          '[Ocean Sentinel] Piper TTS unavailable — voice alert dropped. ' +
            'Start the Piper server (bash hardware/start_piper.sh) to enable voice alerts.',
        )
      }
    })
    .finally(() => {
      if (activeSpeakController === controller) activeSpeakController = null
    })
}

function commandForRisk(risk: string): HardwareCommand {
  if (risk === 'HIGH' || risk === 'CRITICAL') return 'CRITICAL'
  if (risk === 'MODERATE') return 'WARNING'
  return 'SAFE'
}

/**
 * Speaks a voice announcement when the hardware command state changes.
 * Driven by the exact same `currentCommand` that controls the physical LED
 * display — no independent risk calculation.
 */
export function useVoiceAlerts(currentCommand: CommandOut | null | undefined) {
  const prevCommand = useRef<HardwareCommand | undefined>(undefined)

  useEffect(() => {
    const command = currentCommand?.command ?? 'SAFE'
    if (command !== prevCommand.current) {
      prevCommand.current = command
      speak(VOICE_MESSAGES[command])
    }
  }, [currentCommand])
}

/** Map a Fusion MaritimeRisk tier to the corresponding voice message. */
export function speakForRisk(risk: string) {
  speak(VOICE_MESSAGES[commandForRisk(risk)])
}

/** Speak immediately from a manually selected risk/scenario control. */
export function speakForScenarioLevel(level: string): void {
  const normalized = level.toUpperCase()
  switch (normalized) {
    case 'CALM':
    case 'NORMAL':
    case 'SAFE':
      speak(VOICE_MESSAGES.SAFE)
      break
    case 'MODERATE':
    case 'WARNING':
      speak(VOICE_MESSAGES.WARNING)
      break
    case 'HIGH':
    case 'CRITICAL':
    case 'STORM':
      speak(VOICE_MESSAGES.CRITICAL)
      break
  }
}

/**
 * Speaks a voice announcement when the real-time communication status changes.
 *
 * Watches the live packet-loss status derived from ESP32 telemetry sequence
 * numbers and speaks ONLY on state transitions — never for individual packets.
 *
 * State machine:
 *   normal     → degraded   : speak DEGRADED message once
 *   degraded   → poor       : (no voice — already warned)
 *   any        → disconnected: speak LOST message once
 *   disconnected → any linked: speak RESTORED once (the link is back; packet
 *                 loss may still be draining from the rolling window, but the
 *                 outage itself is over — one announcement per recovery)
 *   degraded/poor → normal  : speak RESTORED once (gradual recovery without
 *                 full disconnection)
 *
 * Ignores fluctuations within the same state (e.g. 3% → 4% → 2% all stay
 * "normal" so nothing is spoken).
 */
export function useCommVoiceAlerts(commState: CommVoiceState, lossPct: number) {
  const prev = useRef<CommVoiceState>(commState)
  const restoredAnnouncedRef = useRef(false)

  useEffect(() => {
    const prev_ = prev.current
    if (commState === prev_) return

    prev.current = commState

    // Only speak on specific transitions
    if (commState === 'disconnected' && prev_ !== 'disconnected') {
      restoredAnnouncedRef.current = false
      speak(COMM_MESSAGES.LOST)
    } else if (prev_ === 'disconnected') {
      // Link recovered — announce immediately rather than waiting for the
      // rolling window to drain; never repeat within the same recovery.
      restoredAnnouncedRef.current = true
      speak(COMM_MESSAGES.RESTORED)
    } else if (commState === 'normal') {
      if ((prev_ === 'degraded' || prev_ === 'poor') && !restoredAnnouncedRef.current) {
        restoredAnnouncedRef.current = true
        speak(COMM_MESSAGES.RESTORED)
      }
    } else if (prev_ === 'normal' && commState === 'degraded') {
      restoredAnnouncedRef.current = false
      speak(COMM_MESSAGES.DEGRADED)
    } else if (prev_ === 'normal' && commState === 'poor') {
      restoredAnnouncedRef.current = false
      speak(COMM_MESSAGES.POOR)
    }
    // degraded → poor: no voice (already warned)
    // poor → degraded: no voice (improving but not restored)
  }, [commState, lossPct])
}
