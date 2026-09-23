import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Card } from '@/components/ui/Card'
import { OceanMap } from '@/components/watch/OceanMap'
import { SentinelEvents, type WatchEvent } from '@/components/watch/SentinelEvents'
import { useCommTestStatus } from '@/hooks/useCommTestStatus'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'
import { apiClient, ApiError } from '@/lib/apiClient'
import { headingFromField, pitchFromAccel, rollFromAccel } from '@/lib/attitude'
import { classifyLiveCommunication } from '@/lib/classifications'
import {
  HARDWARE_DEVICE_ID,
  type HardwareStatus,
  type PacketLossStats,
} from '@/types/hardware'
import type { FusionResult } from '@/types/fusion'
import type { AlertResponse } from '@/types/alert'

/* ------------------------------------------------------------------ */
/*  Helpers                                                             */
/* ------------------------------------------------------------------ */

const STALE_AFTER_S = 10

function formatAge(seconds: number | null | undefined): string {
  if (seconds == null) return '—'
  if (seconds < 60) return `${seconds.toFixed(seconds < 10 ? 1 : 0)}s ago`
  const m = Math.floor(seconds / 60)
  return `${m}m ${Math.floor(seconds % 60)}s ago`
}

type DeviceState = 'waiting' | 'offline' | 'stale' | 'live'

function deviceStateOf(status: HardwareStatus | undefined): DeviceState {
  if (!status) return 'waiting'
  if (!status.online) return 'offline'
  if (status.secondsSinceLastSeen != null && status.secondsSinceLastSeen > STALE_AFTER_S) {
    return 'stale'
  }
  return 'live'
}

const DEVICE_STATE_LABEL: Record<DeviceState, string> = {
  waiting: 'CONNECTING',
  offline: 'OFFLINE',
  stale: 'STALE',
  live: 'ONLINE',
}

const DEVICE_STATE_COLOR: Record<DeviceState, string> = {
  waiting: 'text-warning-400',
  offline: 'text-critical-400',
  stale: 'text-warning-400',
  live: 'text-signal-400',
}

const DEVICE_STATE_DOT: Record<DeviceState, string> = {
  waiting: 'bg-warning-500',
  offline: 'bg-critical-500',
  stale: 'bg-warning-500',
  live: 'bg-signal-500',
}

/* ------------------------------------------------------------------ */
/*  Small presentational pieces                                         */
/* ------------------------------------------------------------------ */

function SummaryCard({
  label,
  accent,
  to,
  children,
}: {
  label: string
  accent: 'signal' | 'warning' | 'critical' | 'neutral'
  to?: string
  children: React.ReactNode
}) {
  const accentBorder = {
    signal: 'border-l-signal-600/60',
    warning: 'border-l-warning-600/60',
    critical: 'border-l-critical-600/60',
    neutral: 'border-l-abyss-600',
  }[accent]
  const body = (
    <div
      className={`flex h-full flex-col justify-between gap-2 rounded-lg border border-abyss-600/40 border-l-2 bg-abyss-900/50 p-3 transition-all duration-200 hover:-translate-y-0.5 hover:border-abyss-600/70 hover:shadow-[0_4px_16px_rgba(0,0,0,0.35)] ${accentBorder}`}
    >
      <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
        {label}
      </span>
      {children}
    </div>
  )
  if (to) {
    return (
      <Link to={to} className="block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal-400/60 rounded-lg">
        {body}
      </Link>
    )
  }
  return body
}

function BigValue({ value, sub, tone }: { value: string; sub: string; tone: string }) {
  return (
    <div>
      <p className={`font-mono text-xl font-bold leading-tight ${tone}`}>{value}</p>
      <p className="mt-0.5 text-[10px] uppercase tracking-wide text-mist-600">{sub}</p>
    </div>
  )
}

function SensorRow({
  name,
  state,
  detail,
}: {
  name: string
  state: 'LIVE' | 'ONLINE' | 'STALE' | 'OFFLINE' | 'WAITING' | 'UNAVAILABLE' | 'INITIALIZING'
  detail?: string
}) {
  const color =
    state === 'LIVE' || state === 'ONLINE'
      ? 'text-signal-400'
      : state === 'WAITING' || state === 'INITIALIZING' || state === 'STALE'
        ? 'text-warning-400'
        : 'text-critical-400'
  const dot =
    state === 'LIVE' || state === 'ONLINE'
      ? 'bg-signal-500'
      : state === 'WAITING' || state === 'INITIALIZING' || state === 'STALE'
        ? 'bg-warning-500'
        : 'bg-critical-500'
  return (
    <div className="flex items-center justify-between border-b border-abyss-700/40 py-2 last:border-b-0">
      <div className="flex flex-col">
        <span className="font-mono text-[11px] font-semibold text-mist-300">{name}</span>
        {detail && <span className="text-[9px] text-mist-600">{detail}</span>}
      </div>
      <span className={`flex items-center gap-1.5 text-[10px] font-bold tracking-wider ${color}`}>
        <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
        {state}
      </span>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/*  Event derivation — real state transitions, computed during render   */
/* ------------------------------------------------------------------ */

interface Snapshot {
  comm: string | null
  risk: string | null
  device: DeviceState
  test: boolean
  fusionTs: string | null
}

function snapshotChanged(a: Snapshot, b: Snapshot): boolean {
  return (
    a.comm !== b.comm ||
    a.risk !== b.risk ||
    a.device !== b.device ||
    a.test !== b.test ||
    a.fusionTs !== b.fusionTs
  )
}

/** Pure: map one snapshot transition to the events it represents. */
function eventsForTransition(prev: Snapshot, next: Snapshot): WatchEvent[] {
  const out: Array<Omit<WatchEvent, 'id' | 'timestamp'>> = []
  if (prev.comm !== next.comm && prev.comm !== null && next.comm !== null) {
    if (next.comm === 'HEALTHY') {
      out.push({ severity: 'success', title: 'COMMUNICATION RESTORED', detail: 'Packet stream healthy again' })
    } else if (next.comm === 'LINK LOST') {
      out.push({ severity: 'critical', title: 'COMMUNICATION LOST', detail: 'Telemetry link unavailable' })
    } else {
      out.push({
        severity: next.comm === 'CRITICAL' ? 'critical' : 'warning',
        title: `COMMUNICATION ${next.comm}`,
        detail: 'Live packet-loss threshold crossed',
      })
    }
  }
  if (prev.risk !== next.risk && prev.risk !== null && next.risk !== null) {
    out.push({
      severity: next.risk === 'HIGH' || next.risk === 'CRITICAL' ? 'critical' : next.risk === 'MODERATE' ? 'warning' : 'success',
      title: 'RISK LEVEL CHANGED',
      detail: `${prev.risk} → ${next.risk}`,
    })
  }
  if (prev.device !== next.device) {
    if (next.device === 'offline') {
      out.push({ severity: 'critical', title: 'TELEMETRY OFFLINE', detail: `${HARDWARE_DEVICE_ID} heartbeat lost` })
    } else if (next.device === 'live' && (prev.device === 'offline' || prev.device === 'waiting')) {
      out.push({ severity: 'success', title: 'TELEMETRY RESUMED', detail: `${HARDWARE_DEVICE_ID} streaming` })
    }
  }
  if (prev.test !== next.test) {
    out.push(
      next.test
        ? { severity: 'warning', title: 'COMMUNICATION TEST STARTED', detail: 'Simulated channel-failure drill active' }
        : { severity: 'success', title: 'COMMUNICATION TEST ENDED', detail: 'Channel restored' },
    )
  }
  if (prev.fusionTs !== next.fusionTs && prev.fusionTs !== null && next.fusionTs !== null) {
    out.push({ severity: 'info', title: 'FUSION ASSESSMENT UPDATED', detail: next.risk ? `Overall risk ${next.risk}` : undefined })
  }
  return out.map((e, i) => ({
    ...e,
    id: `${Date.now()}-${i}-${Math.random().toString(36).slice(2, 7)}`,
    timestamp: new Date().toISOString(),
  }))
}

/* ------------------------------------------------------------------ */
/*  Main page                                                           */
/* ------------------------------------------------------------------ */

/**
 * The Watch — live operational overview. Answers: is the system alive, what
 * is the maritime risk, are sensors/communication healthy, does the operator
 * need to pay attention. Consumes ONLY existing live data sources (shared
 * query keys); detailed analysis stays in Fusion Intelligence, Vessel
 * Telemetry and the Communication module pages.
 */
export function DashboardPage() {
  const [now, setNow] = useState(() => Date.now())
  const reducedMotion = usePrefersReducedMotion()
  useEffect(() => {
    const iv = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(iv)
  }, [])

  // ── Existing live sources (query keys shared with their detail pages) ──
  const statusQuery = useQuery({
    queryKey: ['hardware', 'status'],
    queryFn: () =>
      apiClient.get<HardwareStatus>('/api/v1/hardware/status', {
        device_id: HARDWARE_DEVICE_ID,
      }),
    refetchInterval: 2_000,
  })
  const packetQuery = useQuery({
    queryKey: ['packet-loss', HARDWARE_DEVICE_ID],
    queryFn: () =>
      apiClient.get<PacketLossStats>('/api/v1/hardware/packet-loss', {
        device_id: HARDWARE_DEVICE_ID,
        window: 60,
      }),
    refetchInterval: 2_000,
  })
  // Existing backend endpoint, first consumed here. 404 simply means no
  // assessment has been run yet — that is an empty state, not an error.
    const fusionQuery = useQuery({
    queryKey: ['fusion', 'latest'],
    queryFn: async () => {
      try {
        return await apiClient.get<FusionResult>('/api/v1/fusion/latest')
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null
        throw e
      }
    },
    refetchInterval: 10_000,
  })

  const alertQuery = useQuery({
    queryKey: ['alerts', 'latest'],
    queryFn: async () => {
      try {
        return await apiClient.get<AlertResponse>('/api/v1/alerts/latest')
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null
        throw e
      }
    },
    refetchInterval: 10_000,
  })
  const healthQuery = useQuery({
    queryKey: ['system-status'],
    queryFn: () => apiClient.get<{ status: string }>('/api/v1/health'),
    refetchInterval: 30_000,
  })
  const commTestQuery = useCommTestStatus()

  const status = statusQuery.data
  const stats = packetQuery.data
  const fusion = fusionQuery.data ?? null
  const latestAlert = alertQuery.data ?? null
  const testActive = commTestQuery.data?.active ?? false

  const dState = deviceStateOf(status)
  const headingDeg = useMemo(
    () => headingFromField(status?.lastTelemetry?.magneticField),
    [status?.lastTelemetry?.magneticField],
  )
  const rollDeg = useMemo(
    () => rollFromAccel(status?.lastTelemetry?.accelerometer),
    [status?.lastTelemetry?.accelerometer],
  )
  const pitchDeg = useMemo(
    () => pitchFromAccel(status?.lastTelemetry?.accelerometer),
    [status?.lastTelemetry?.accelerometer],
  )
  const commClass = stats ? classifyLiveCommunication(stats) : null

  const sensorMpu = status?.lastTelemetry?.sensorStatus.mpu6050
  const sensorMag = status?.lastTelemetry?.sensorStatus.magnetometer

  // Hazards shown on the map — derived ONLY from real fusion/comm outputs.
  const hazards = useMemo(() => {
    const out: string[] = []
    if (fusion) {
      for (const m of fusion.moduleDetails) {
        if (!m.available || m.risk_score == null) continue
        if (m.module === 'wave' && m.risk_score >= 0.45) out.push('Elevated wave conditions')
        if (m.module === 'geomagnetic' && m.risk_score >= 0.45) out.push('Geomagnetic disturbance')
      }
      if (fusion.overallRisk === 'HIGH' || fusion.overallRisk === 'CRITICAL') {
        out.push(`${fusion.overallRisk} maritime risk`)
      }
    }
    if (commClass && (commClass.label === 'DEGRADED' || commClass.label === 'CRITICAL')) {
      out.push(`Communication ${commClass.label.toLowerCase()}`)
    }
    return out
  }, [fusion, commClass])

  // ── Sentinel events — real state transitions observed since page open ──
  const [events, setEvents] = useState<WatchEvent[]>(() => [
    {
      id: 'watch-init',
      timestamp: new Date().toISOString(),
      severity: 'info',
      title: 'WATCH INITIALIZED',
      detail: 'Monitoring live telemetry, fusion and communication sources',
    },
  ])

  const commLabel = commClass?.label ?? null
  const risk = fusion?.overallRisk ?? null
  const snapshot: Snapshot = useMemo(
    () => ({
      comm: commLabel,
      risk,
      device: dState,
      test: testActive,
      fusionTs: fusion?.predictionTimestamp ?? null,
    }),
    [commLabel, risk, dState, testActive, fusion?.predictionTimestamp],
  )
  const [prevSnap, setPrevSnap] = useState<Snapshot | null>(null)
  if (prevSnap === null) {
    setPrevSnap(snapshot)
  } else if (snapshotChanged(prevSnap, snapshot)) {
    const derived = eventsForTransition(prevSnap, snapshot)
    setPrevSnap(snapshot)
    if (derived.length > 0) {
      setEvents((e) => [...derived.slice().reverse(), ...e].slice(0, 30))
    }
  }

  // ── Header system state ──
  const systemOffline = healthQuery.isError
  const headerState = systemOffline
    ? { dot: 'bg-critical-500', text: 'text-critical-400', label: 'OFFLINE' }
    : dState === 'stale' || dState === 'offline'
      ? { dot: 'bg-warning-500', text: 'text-warning-400', label: 'STALE TELEMETRY' }
      : statusQuery.isLoading
        ? { dot: 'bg-mist-500', text: 'text-mist-400', label: 'CONNECTING…' }
        : { dot: 'bg-signal-500', text: 'text-signal-400', label: 'SYSTEM OPERATIONAL' }

  // ── Situation panel ──
  const situation = (() => {
    if (systemOffline) {
      return { tone: 'critical' as const, icon: '✕', title: 'SYSTEM OFFLINE', lines: ['Unable to reach the Ocean Sentinel backend. Retrying…'] }
    }
    if (testActive) {
      return {
        tone: 'warning' as const,
        icon: '⚠',
        title: 'SIMULATED CHANNEL FAILURE — DRILL',
        lines: [
          'Communication-loss simulation is active at the backend boundary. This is a test, not a hardware fault.',
          'Restore it from the Communication Module.',
        ],
      }
    }
    if (dState === 'offline' || commLabel === 'LINK LOST') {
      return { tone: 'critical' as const, icon: '⚠', title: 'COMMUNICATION LOST', lines: ['Telemetry link unavailable. Waiting for the ESP32 stream to resume…'] }
    }
    if (commLabel === 'DEGRADED' || commLabel === 'CRITICAL') {
      return {
        tone: commLabel === 'CRITICAL' ? ('critical' as const) : ('warning' as const),
        icon: '⚠',
        title: `COMMUNICATION ${commLabel}`,
        lines: [
          'Telemetry packets are being lost.',
          `Packet loss ${stats?.packetLossPct.toFixed(1)}% over the last ${stats?.windowS ?? 60}s window.`,
        ],
      }
    }
    if (dState === 'stale') {
      return { tone: 'warning' as const, icon: '⚠', title: 'STALE TELEMETRY', lines: [`Last update ${formatAge(status?.secondsSinceLastSeen)}. Sensors may be unavailable.`] }
    }
    if (fusion && (fusion.overallRisk === 'HIGH' || fusion.overallRisk === 'CRITICAL' || fusion.overallRisk === 'MODERATE')) {
      return {
        tone: fusion.overallRisk === 'MODERATE' ? ('warning' as const) : ('critical' as const),
        icon: '⚠',
        title: `${fusion.overallRisk} MARITIME RISK`,
        lines: [
          fusion.reasoning[0] ?? 'Fusion assessment elevated — review module details.',
          `Score ${Math.round(fusion.riskScore * 100)} · confidence ${Math.round(fusion.overallConfidence * 100)}% · updated ${formatAge((now - new Date(fusion.predictionTimestamp).getTime()) / 1000)}`,
        ],
      }
    }
    if (dState === 'live') {
      return {
        tone: 'nominal' as const,
        icon: '✓',
        title: fusion ? 'SYSTEM NOMINAL' : 'TELEMETRY LIVE',
        lines: [
          fusion
            ? 'No active maritime hazards detected. All available sensors and communication links are healthy.'
            : 'Live sensor stream healthy. No fusion assessment has been run yet — see Fusion Intelligence.',
        ],
      }
    }
    return { tone: 'nominal' as const, icon: '◌', title: 'CONNECTING TO OCEAN SENTINEL TELEMETRY', lines: ['Waiting for ESP32…'] }
  })()

  const situationTone =
    situation.tone === 'critical'
      ? 'border-critical-600/50 bg-critical-500/[0.06]'
      : situation.tone === 'warning'
        ? 'border-warning-600/50 bg-warning-500/[0.06]'
        : 'border-signal-600/40 bg-signal-500/[0.05]'
  const situationText =
    situation.tone === 'critical' ? 'text-critical-400' : situation.tone === 'warning' ? 'text-warning-400' : 'text-signal-400'

  const geoDetail = fusion?.moduleDetails.find((m) => m.module === 'geomagnetic')

  return (
    <div className="flex flex-col gap-6">
      {/* ── Top operational header ── */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold tracking-wide text-white">OCEAN SENTINEL</h1>
          <p className="text-xs uppercase tracking-widest text-mist-500">Live Maritime Operations</p>
        </div>
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-2">
            <span className="relative flex h-2 w-2">
              {(headerState.label === 'SYSTEM OPERATIONAL' || headerState.label === 'STALE TELEMETRY') && !reducedMotion && (
                <span className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-40 ${headerState.dot}`} />
              )}
              <span className={`relative inline-flex h-2 w-2 rounded-full ${headerState.dot}`} />
            </span>
            <span className={`text-[11px] font-bold uppercase tracking-wider ${headerState.text}`}>
              {headerState.label}
            </span>
          </span>
          <span className="font-mono text-[10px] text-mist-500">
            Last update: {formatAge(status?.secondsSinceLastSeen)}
          </span>
        </div>
      </div>

      {/* ── Row 1: summary cards ── */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {/* Active stations — the registry API does not exist yet; the only
            station that actually exists in the system is the live ESP32. */}
        <SummaryCard
          label="Active Stations"
          accent={dState === 'live' || dState === 'stale' ? 'signal' : dState === 'waiting' ? 'neutral' : 'critical'}
        >
          <BigValue
            value={status ? (dState === 'live' || dState === 'stale' ? '1' : '0') : '—'}
            sub={
              status
                ? dState === 'live' || dState === 'stale'
                  ? 'active · 1 registered'
                  : 'none active · 1 registered'
                : 'waiting for station telemetry'
            }
            tone={status && (dState === 'live' || dState === 'stale') ? 'text-white' : 'text-mist-600'}
          />
          <div className="flex items-center justify-between rounded-md bg-abyss-950/60 px-2 py-1.5">
            <span className="font-mono text-[10px] font-semibold text-mist-300">{HARDWARE_DEVICE_ID.toUpperCase()}</span>
            <span className={`flex items-center gap-1 text-[9px] font-bold tracking-wider ${DEVICE_STATE_COLOR[dState]}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${DEVICE_STATE_DOT[dState]}`} />
              {DEVICE_STATE_LABEL[dState]}
            </span>
          </div>
        </SummaryCard>

        {/* Overall maritime risk — displays the EXISTING fusion result only */}
        <SummaryCard
          label="Overall Maritime Risk"
          accent={
            fusion
              ? fusion.overallRisk === 'HIGH' || fusion.overallRisk === 'CRITICAL'
                ? 'critical'
                : fusion.overallRisk === 'MODERATE'
                  ? 'warning'
                  : 'signal'
              : 'neutral'
          }
          to="/fusion"
        >
          {fusion ? (
            <>
              <BigValue
                value={fusion.overallRisk}
                sub={`${Math.round(fusion.riskScore * 100)} · confidence ${Math.round(fusion.overallConfidence * 100)}%`}
                tone={
                  fusion.overallRisk === 'HIGH' || fusion.overallRisk === 'CRITICAL'
                    ? 'text-critical-400'
                    : fusion.overallRisk === 'MODERATE'
                      ? 'text-warning-400'
                      : 'text-signal-400'
                }
              />
              <span className="font-mono text-[9px] text-mist-600">
                assessed {formatAge((now - new Date(fusion.predictionTimestamp).getTime()) / 1000)} · view fusion →
              </span>
            </>
          ) : (
            <BigValue value="—" sub="no fusion assessment" tone="text-mist-600" />
          )}
        </SummaryCard>

        {/* Geomagnetic status — from the stored fusion assessment's module detail */}
        <SummaryCard label="Geomagnetic Status" accent={geoDetail?.available && (geoDetail.risk_score ?? 0) >= 0.45 ? 'warning' : 'neutral'} to="/data/geomagnetic">
          {geoDetail?.available ? (
            <>
              <BigValue
                value={`score ${Math.round((geoDetail.risk_score ?? 0) * 100)}`}
                sub="geomagnetic module"
                tone={(geoDetail.risk_score ?? 0) >= 0.45 ? 'text-warning-400' : 'text-white'}
              />
              <p className="truncate text-[10px] text-mist-500" title={geoDetail.raw_summary}>
                {geoDetail.raw_summary}
              </p>
            </>
          ) : (
            <BigValue value="—" sub={fusion ? 'geomagnetic data unavailable' : 'no fusion assessment'} tone="text-mist-600" />
          )}
        </SummaryCard>

        {/* Communication health — EXISTING live pipeline only */}
        <SummaryCard
          label="Communication Health"
          accent={
            commClass
              ? commClass.label === 'HEALTHY'
                ? 'signal'
                : commClass.label === 'DEGRADED'
                  ? 'warning'
                  : 'critical'
              : 'neutral'
          }
          to="/data/communication"
        >
          {commClass && stats ? (
            <>
              <BigValue
                value={`${stats.packetLossPct.toFixed(1)}%`}
                sub={`packet loss · ${commClass.label}`}
                tone={
                  commClass.label === 'HEALTHY'
                    ? 'text-signal-400'
                    : commClass.label === 'DEGRADED'
                      ? 'text-warning-400'
                      : 'text-critical-400'
                }
              />
              <span className="font-mono text-[9px] text-mist-600">live pipeline · view details →</span>
            </>
          ) : (
            <BigValue value="—" sub="communication data unavailable" tone="text-mist-600" />
          )}
        </SummaryCard>
      </div>
            {/* ── Active software alert ── */}
      {latestAlert && !latestAlert.acknowledged_at && (
        <Card>
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span
                  className={`h-2 w-2 rounded-full ${
                    latestAlert.alert_level === 'urgent'
                      ? 'bg-critical-500'
                      : latestAlert.alert_level === 'advisory'
                        ? 'bg-warning-500'
                        : 'bg-signal-500'
                  }`}
                />
                <p
                  className={`text-sm font-bold tracking-wide ${
                    latestAlert.alert_level === 'urgent'
                      ? 'text-critical-400'
                      : latestAlert.alert_level === 'advisory'
                        ? 'text-warning-400'
                        : 'text-signal-400'
                  }`}
                >
                  {latestAlert.title}
                </p>
              </div>

              <span
                className={`rounded border px-2 py-0.5 text-[9px] font-bold uppercase tracking-widest ${
                  latestAlert.alert_level === 'urgent'
                    ? 'border-critical-600/50 bg-critical-500/10 text-critical-400'
                    : latestAlert.alert_level === 'advisory'
                      ? 'border-warning-600/50 bg-warning-500/10 text-warning-400'
                      : 'border-signal-600/50 bg-signal-500/10 text-signal-400'
                }`}
              >
                {latestAlert.alert_level}
              </span>
            </div>

            <p className="text-[11px] leading-relaxed text-mist-300">
              {latestAlert.message}
            </p>

            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <div className="rounded-lg border border-abyss-600/40 bg-abyss-950/60 p-2">
                <p className="text-[9px] uppercase tracking-wider text-mist-600">Risk</p>
                <p className="font-mono text-sm font-bold text-white">
                  {latestAlert.risk_tier} · {Math.round(latestAlert.risk_score * 100)}
                </p>
              </div>

              <div className="rounded-lg border border-abyss-600/40 bg-abyss-950/60 p-2">
                <p className="text-[9px] uppercase tracking-wider text-mist-600">Confidence</p>
                <p className="font-mono text-sm font-bold text-white">
                  {Math.round(latestAlert.confidence * 100)}%
                </p>
              </div>

              <div className="rounded-lg border border-abyss-600/40 bg-abyss-950/60 p-2">
                <p className="text-[9px] uppercase tracking-wider text-mist-600">Modules</p>
                <p className="font-mono text-sm font-bold text-white">
                  {latestAlert.affected_modules.length}
                </p>
              </div>

              <div className="rounded-lg border border-abyss-600/40 bg-abyss-950/60 p-2">
                <p className="text-[9px] uppercase tracking-wider text-mist-600">Alert ID</p>
                <p className="font-mono text-sm font-bold text-white">
                  #{latestAlert.id}
                </p>
              </div>
            </div>

            {latestAlert.affected_modules.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {latestAlert.affected_modules.map((module) => (
                  <span
                    key={module}
                    className="rounded border border-abyss-600/50 bg-abyss-950/60 px-2 py-1 text-[9px] font-mono uppercase tracking-wide text-mist-400"
                  >
                    {module}
                  </span>
                ))}
              </div>
            )}
          </div>
        </Card>
      )}
            {/* ── AI module status ── */}
      {fusion && (
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">AI Module Status</p>
              <p className="text-[9px] uppercase tracking-widest text-mist-600">
                Current Fusion inputs
              </p>
            </div>
            <Link to="/fusion" className="text-[10px] text-signal-400 hover:text-signal-300">
              Fusion Intelligence →
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
            {(
              [
                ['wave', 'WAVE AI'],
                ['geomagnetic', 'GEOMAGNETIC AI'],
                ['communication', 'COMMUNICATION AI'],
                ['cv', 'COMPUTER VISION AI'],
              ] as const
            ).map(([moduleName, label]) => {
              const module = fusion.moduleDetails.find((item) => item.module === moduleName)
              const available = module?.available === true
              const riskScore = module?.risk_score
              const confidence = module?.confidence

              const statusTone = available
                ? riskScore != null && riskScore >= 0.7
                  ? 'text-critical-400'
                  : riskScore != null && riskScore >= 0.45
                    ? 'text-warning-400'
                    : 'text-signal-400'
                : 'text-mist-500'

              const statusDot = available
                ? riskScore != null && riskScore >= 0.7
                  ? 'bg-critical-500'
                  : riskScore != null && riskScore >= 0.45
                    ? 'bg-warning-500'
                    : 'bg-signal-500'
                : 'bg-mist-600'

              return (
                <div
                  key={moduleName}
                  className="rounded-lg border border-abyss-600/40 bg-abyss-950/60 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
                      {label}
                    </span>

                    <span className={`flex items-center gap-1.5 text-[9px] font-bold uppercase tracking-wider ${statusTone}`}>
                      <span className={`h-1.5 w-1.5 rounded-full ${statusDot}`} />
                      {available ? 'AVAILABLE' : 'UNAVAILABLE'}
                    </span>
                  </div>

                  <div className="mt-3 flex items-end justify-between gap-3">
                    <div>
                      <p className={`font-mono text-lg font-bold ${statusTone}`}>
                        {available && riskScore != null
                          ? `${Math.round(riskScore * 100)}`
                          : '—'}
                      </p>
                      <p className="text-[9px] uppercase tracking-wide text-mist-600">
                        risk score
                      </p>
                    </div>

                    <div className="text-right">
                      <p className="font-mono text-sm font-bold text-white">
                        {available && confidence != null
                          ? `${Math.round(confidence * 100)}%`
                          : '—'}
                      </p>
                      <p className="text-[9px] uppercase tracking-wide text-mist-600">
                        confidence
                      </p>
                    </div>
                  </div>

                  <div className="mt-2 border-t border-abyss-700/40 pt-2">
                    <p className="truncate text-[9px] text-mist-500" title={module?.raw_summary ?? ''}>
                      {available
                        ? module?.raw_summary ?? 'No module summary available'
                        : module?.unavailable_reason ?? 'No current Fusion input'}
                    </p>
                  </div>

                  {module?.is_preliminary && (
                    <span className="mt-2 inline-block rounded border border-warning-600/40 bg-warning-500/5 px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest text-warning-400">
                      Preliminary
                    </span>
                  )}
                </div>
              )
            })}
          </div>
        </Card>
      )}

      {/* ── Row 2: operational map + situation/sensors ── */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" padded={false}>
          <div className="flex items-center justify-between px-4 pt-3">
            <p className="text-sm font-medium text-white">Operational View</p>
            <span className="font-mono text-[9px] uppercase tracking-widest text-mist-600">
              schematic — no positioning source in pipeline
            </span>
          </div>
          <div className="p-3">
            <OceanMap
              headingDeg={headingDeg}
              rollDeg={rollDeg}
              pitchDeg={pitchDeg}
              online={dState === 'live' || dState === 'stale'}
              deviceLabel={HARDWARE_DEVICE_ID}
              testMode={testActive}
              hazards={hazards}
            />
          </div>
        </Card>

        <div className="flex flex-col gap-4">
          {/* Current situation */}
          <div className={`rounded-xl border p-4 transition-colors duration-500 ${situationTone}`}>
            <p className={`flex items-center gap-2 text-sm font-bold tracking-wide ${situationText}`}>
              <span aria-hidden>{situation.icon}</span>
              {situation.title}
            </p>
            {situation.lines.map((l, i) => (
              <p key={i} className="mt-1 text-[11px] leading-relaxed text-mist-400">
                {l}
              </p>
            ))}
          </div>

          {/* Sensor health — status only; raw values live in Vessel Telemetry */}
          <Card>
            <div className="mb-1 flex items-center justify-between">
              <p className="text-sm font-medium text-white">Sensor Health</p>
              <Link to="/hardware" className="text-[10px] text-signal-400 hover:text-signal-300">
                Vessel Telemetry →
              </Link>
            </div>
            <SensorRow
              name="MPU6050"
              state={
                !telemetryAvailable(dState)
                  ? dState === 'waiting' ? 'WAITING' : 'OFFLINE'
                  : sensorMpu === 'ok'
                    ? 'ONLINE'
                    : sensorMpu === 'initializing'
                      ? 'INITIALIZING'
                      : 'UNAVAILABLE'
              }
              detail="accelerometer · gyroscope"
            />
            <SensorRow
              name="HMC5883L"
              state={
                !telemetryAvailable(dState)
                  ? dState === 'waiting' ? 'WAITING' : 'OFFLINE'
                  : sensorMag === 'ok'
                    ? 'ONLINE'
                    : sensorMag === 'initializing'
                      ? 'INITIALIZING'
                      : 'UNAVAILABLE'
              }
              detail={headingDeg !== null ? `heading ${Math.round(headingDeg)}°` : 'magnetometer'}
            />
            <SensorRow name="ESP32" state={dState === 'live' ? 'ONLINE' : dState === 'waiting' ? 'WAITING' : DEVICE_STATE_LABEL[dState] as 'OFFLINE' | 'STALE'} detail={formatAge(status?.secondsSinceLastSeen)} />
            <SensorRow
              name="TELEMETRY"
              state={dState === 'live' ? 'LIVE' : dState === 'waiting' ? 'WAITING' : dState === 'stale' ? 'STALE' : 'OFFLINE'}
              detail={status?.lastTelemetry ? `seq ${status.lastTelemetry.sequence}` : undefined}
            />
          </Card>
        </div>
      </div>

      {/* ── Row 3: communication summary + sentinel events ── */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <div className="mb-2 flex items-center justify-between">
            <p className="text-sm font-medium text-white">Communication</p>
            <div className="flex items-center gap-2">
              {testActive && (
                <span className="rounded border border-critical-600/50 bg-critical-500/10 px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest text-critical-400">
                  Test Mode
                </span>
              )}
              <Link to="/data/communication" className="text-[10px] text-signal-400 hover:text-signal-300">
                Details →
              </Link>
            </div>
          </div>
          {stats ? (
            <>
              <div className="mb-3 flex items-center gap-2">
                <span
                  className={`h-2 w-2 rounded-full ${
                    commClass?.label === 'HEALTHY'
                      ? 'bg-signal-500'
                      : commClass?.label === 'DEGRADED'
                        ? 'bg-warning-500'
                        : 'bg-critical-500'
                  }`}
                />
                <span
                  className={`text-xs font-bold tracking-wider ${
                    commClass?.label === 'HEALTHY'
                      ? 'text-signal-400'
                      : commClass?.label === 'DEGRADED'
                        ? 'text-warning-400'
                        : 'text-critical-400'
                  }`}
                >
                  {commClass?.label ?? 'DATA UNAVAILABLE'}
                </span>
                <span className="ml-auto font-mono text-[10px] text-mist-500">
                  Last packet: {stats.lastSeen ? formatAge((now - new Date(stats.lastSeen).getTime()) / 1000) : '—'}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {[
                  ['Sent', stats.packetsSent],
                  ['Received', stats.packetsReceived],
                  ['Lost', stats.packetsLost],
                  ['Loss', `${stats.packetLossPct.toFixed(1)}%`],
                ].map(([k, v]) => (
                  <div key={k as string} className="rounded-lg border border-abyss-600/40 bg-abyss-950/60 p-2">
                    <p className="text-[9px] uppercase tracking-wider text-mist-600">{k}</p>
                    <p className={`font-mono text-base font-bold ${(k === 'Lost' && typeof v === 'number' && v > 0) || k === 'Loss' ? (stats.packetLossPct > 20 ? 'text-critical-400' : stats.packetLossPct > 5 ? 'text-warning-400' : 'text-white') : 'text-white'}`}>
                      {v}
                    </p>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <p className="py-6 text-center text-xs text-mist-600">
              {packetQuery.isLoading ? 'Connecting to communication telemetry…' : 'Communication data unavailable'}
            </p>
          )}
        </Card>

        <Card>
          <div className="mb-2 flex items-center justify-between">
            <p className="text-sm font-medium text-white">Sentinel Events</p>
            <span className="font-mono text-[9px] uppercase tracking-widest text-mist-600">this session</span>
          </div>
          <SentinelEvents events={events} />
        </Card>
      </div>
    </div>
  )
}

function telemetryAvailable(state: DeviceState): boolean {
  return state === 'live' || state === 'stale'
}
