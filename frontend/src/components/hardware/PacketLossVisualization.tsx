import { useEffect, useRef, useState, useCallback, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/apiClient'
import { useCommVoiceAlerts, type CommVoiceState } from '@/hooks/useVoiceAlerts'
import { useCommTestStatus } from '@/hooks/useCommTestStatus'
import { CommTestPanel } from '@/components/hardware/CommTestPanel'
import { HARDWARE_DEVICE_ID, type PacketLossStats } from '@/types/hardware'

/* ------------------------------------------------------------------ */
/*  Types                                                               */
/* ------------------------------------------------------------------ */

interface AnimatedPacket {
  id: number
  lost: boolean
  progress: number
  fadeOut: number
  lane: number
}

/** A local graph data point derived from the live stats endpoint. */
interface GraphPoint {
  timestamp: string
  lossPct: number
}

/* ------------------------------------------------------------------ */
/*  Constants                                                           */
/* ------------------------------------------------------------------ */

const STATUS_CONFIG = {
  good: { label: 'EXCELLENT', color: '#1fe1c4', ring: 'rgba(31,225,196,0.25)', icon: '●' },
  degraded: { label: 'DEGRADED', color: '#fbbf24', ring: 'rgba(251,191,36,0.25)', icon: '●' },
  poor: { label: 'CRITICAL', color: '#ef4444', ring: 'rgba(239,68,68,0.25)', icon: '●' },
} as const

function getStatus(lossPct: number): 'good' | 'degraded' | 'poor' {
  if (lossPct <= 5) return 'good'
  if (lossPct <= 20) return 'degraded'
  return 'poor'
}

/* ------------------------------------------------------------------ */
/*  Helpers                                                             */
/* ------------------------------------------------------------------ */

function formatTime(iso: string): string {
  const d = new Date(iso)
  return `${d.getMinutes()}:${String(d.getSeconds()).padStart(2, '0')}`
}

function formatAge(iso: string, nowMs: number): string {
  const ms = nowMs - new Date(iso).getTime()
  const s = Math.max(0, ms / 1000)
  if (s < 1) return 'just now'
  if (s < 60) return `${s.toFixed(1)}s ago`
  const m = Math.floor(s / 60)
  return `${m}m ${Math.floor(s % 60)}s ago`
}

function smoothPath(pts: { x: number; y: number }[]): string {
  if (pts.length < 2) return ''
  const first = pts[0]
  if (!first) return ''
  let d = `M ${first.x.toFixed(1)} ${first.y.toFixed(1)}`
  for (let i = 1; i < pts.length; i++) {
    const prev = pts[i - 1]!
    const cur = pts[i]!
    const cpx = (prev.x + cur.x) / 2
    d += ` C ${cpx.toFixed(1)} ${prev.y.toFixed(1)}, ${cpx.toFixed(1)} ${cur.y.toFixed(1)}, ${cur.x.toFixed(1)} ${cur.y.toFixed(1)}`
  }
  return d
}

/* ------------------------------------------------------------------ */
/*  Main component                                                      */
/* ------------------------------------------------------------------ */

export function PacketLossVisualization() {
  const [packets, setPackets] = useState<AnimatedPacket[]>([])
  const [now, setNow] = useState(() => Date.now())
  const packetIdRef = useRef(0)
  const lastSpawnRef = useRef(0)

  const statsQuery = useQuery({
    queryKey: ['packet-loss', HARDWARE_DEVICE_ID],
    queryFn: () =>
      apiClient.get<PacketLossStats>('/api/v1/hardware/packet-loss', {
        device_id: HARDWARE_DEVICE_ID,
        window: 60,
      }),
    refetchInterval: 2000,
  })

  const stats = statsQuery.data
  // No stats yet (loading, error, or no packets in the window) must NOT be
  // rendered as 0% loss / 100% reliability — that reads as a perfect link.
  // Those are only meaningful once the endpoint has actually returned data.
  const hasStats = stats != null
  const lossPct = stats?.packetLossPct ?? 0
  const status = getStatus(lossPct)
  const isConnected = stats?.isConnected ?? false
  const reliability = useMemo(() => Math.max(0, 100 - lossPct), [lossPct])

  // TEST MODE state — when the simulation is active, the lost-telemetry state
  // shown below is an injected drill, so it is labelled as such everywhere.
  const commTestQuery = useCommTestStatus()
  const testModeActive = commTestQuery.data?.active ?? false

  // ── Rolling graph history — accumulated from the SAME stats endpoint ──
  // This ensures the graph always shows exactly the same value as the cards.
  const [graphHistory, setGraphHistory] = useState<GraphPoint[]>([])
  const prevStatsRef = useRef(statsQuery.data)
  const MAX_GRAPH_POINTS = 60

  // Append a new point when stats data changes.
  // Uses requestAnimationFrame to avoid synchronous setState inside the effect.
  useEffect(() => {
    if (!statsQuery.data || statsQuery.data === prevStatsRef.current) return
    prevStatsRef.current = statsQuery.data
    const ts = new Date().toISOString()
    const currentLoss = statsQuery.data.packetLossPct
    requestAnimationFrame(() => {
      setGraphHistory((prev) => {
        const next = [...prev, { timestamp: ts, lossPct: currentLoss }]
        return next.length > MAX_GRAPH_POINTS ? next.slice(-MAX_GRAPH_POINTS) : next
      })
    })
  }, [statsQuery.data])

  // Derive communication state for voice alerts
  const commState: CommVoiceState = useMemo(() => {
    if (!isConnected) return 'disconnected'
    if (status === 'good') return 'normal'
    return status
  }, [isConnected, status])

  // Voice alerts on communication state changes (real telemetry only)
  useCommVoiceAlerts(commState, lossPct)

  // Clock tick for age display
  useEffect(() => {
    const iv = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(iv)
  }, [])

  // Spawn packets at real telemetry rate
  const spawnPacket = useCallback(() => {
    const t = Date.now()
    if (t - lastSpawnRef.current < 800) return
    lastSpawnRef.current = t
    const isLost = Math.random() * 100 < lossPct
    const id = ++packetIdRef.current
    const lane = Math.floor(Math.random() * 3)
    setPackets((prev) => {
      const next = [...prev, { id, lost: isLost, progress: 0, fadeOut: 1, lane }]
      return next.length > 24 ? next.slice(-24) : next
    })
  }, [lossPct])

  useEffect(() => {
    if (!isConnected) return
    const iv = setInterval(spawnPacket, 900)
    return () => clearInterval(iv)
  }, [isConnected, spawnPacket])

  // Animate packets
  useEffect(() => {
    const iv = setInterval(() => {
      setPackets((prev) =>
        prev
          .map((p) => {
            const speed = p.lost ? 0.007 : 0.011
            const next = { ...p, progress: p.progress + speed }
            if (p.lost && next.progress > 0.4) {
              next.fadeOut = Math.max(0, next.fadeOut - 0.035)
            }
            return next
          })
          .filter((p) => p.progress < 1.1 && p.fadeOut > 0.01),
      )
    }, 30)
    return () => clearInterval(iv)
  }, [])

  return (
    <div className="flex flex-col gap-4">
      {/* ── Packet flow pipeline ── */}
      <PacketFlow packets={packets} isConnected={isConnected} />

      {/* ── Live status bar ── */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <StatusBadge isConnected={isConnected} lastSeen={stats?.lastSeen} nowMs={now} />
          {testModeActive && (
            <span className="rounded border border-critical-600/50 bg-critical-500/10 px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest text-critical-400">
              Test Mode
            </span>
          )}
        </div>
        <HealthBadge reliability={reliability} status={status} hasStats={hasStats} />
      </div>

      {/* ── Metric cards ── */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <MetricCard
          icon={
            <svg viewBox="0 0 16 16" className="h-4 w-4">
              <path
                d="M2 4h12M2 8h12M2 12h8"
                stroke="currentColor"
                strokeWidth="1.5"
                fill="none"
                strokeLinecap="round"
              />
            </svg>
          }
          label="Packets Sent"
          value={stats?.packetsSent ?? 0}
          accent="cyan"
        />
        <MetricCard
          icon={
            <svg viewBox="0 0 16 16" className="h-4 w-4">
              <path
                d="M3 8.5l3 3 7-7"
                stroke="currentColor"
                strokeWidth="1.5"
                fill="none"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          }
          label="Packets Received"
          value={stats?.packetsReceived ?? 0}
          accent="cyan"
        />
        <MetricCard
          icon={
            <svg viewBox="0 0 16 16" className="h-4 w-4">
              <path
                d="M4 4l8 8M12 4l-8 8"
                stroke="currentColor"
                strokeWidth="1.5"
                fill="none"
                strokeLinecap="round"
              />
            </svg>
          }
          label="Packets Lost"
          value={stats?.packetsLost ?? 0}
          accent={stats?.packetsLost ? 'red' : 'cyan'}
        />
        <MetricCard
          icon={
            <svg viewBox="0 0 16 16" className="h-4 w-4">
              <circle cx="8" cy="8" r="6" stroke="currentColor" strokeWidth="1.5" fill="none" />
              <path
                d="M8 4v4l3 2"
                stroke="currentColor"
                strokeWidth="1.5"
                fill="none"
                strokeLinecap="round"
              />
            </svg>
          }
          label="Packet Loss"
          value={hasStats ? `${lossPct.toFixed(1)}%` : 'No data'}
          accent={!hasStats ? 'cyan' : lossPct > 20 ? 'red' : lossPct > 5 ? 'amber' : 'cyan'}
        />
      </div>

      {/* ── Graph + health panel ── */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-[1fr_160px]">
        <PacketLossGraph history={graphHistory} lossPct={lossPct} isConnected={isConnected} />
        <CommHealthPanel reliability={reliability} stats={stats} />
      </div>

      {/* ── Legend ── */}
      <div className="flex items-center justify-center gap-5 text-[10px] text-mist-500">
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2 w-2 rounded-full bg-signal-500 shadow-[0_0_4px_rgba(31,225,196,0.4)]" />
          Received
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2 w-2 rounded-full bg-critical-500 shadow-[0_0_4px_rgba(239,68,68,0.4)]" />
          Lost
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-[6px] w-4 border-b border-dashed border-mist-600" />
          Link
        </span>
      </div>

      {/* ── Communication TEST MODE — injects a controlled channel failure ── */}
      <CommTestPanel />
    </div>
  )
}

/* ================================================================== */
/*  SUB-COMPONENTS                                                      */
/* ================================================================== */

/* ── Status badge ──────────────────────────────────────────────────── */

function StatusBadge({
  isConnected,
  lastSeen,
  nowMs,
}: {
  isConnected: boolean
  lastSeen?: string | null
  nowMs: number
}) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="relative flex h-2.5 w-2.5">
        {isConnected && (
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-signal-400 opacity-40" />
        )}
        <span
          className={`relative inline-flex h-2.5 w-2.5 rounded-full ${
            isConnected ? 'bg-signal-500' : 'bg-critical-500'
          }`}
        />
      </span>
      <div className="flex flex-col">
        <span
          className={`text-xs font-semibold tracking-wide ${
            isConnected ? 'text-signal-400' : 'text-critical-400'
          }`}
        >
          {isConnected ? 'TELEMETRY LIVE' : 'TELEMETRY LOST'}
        </span>
        {lastSeen && (
          <span className="text-[10px] text-mist-500">
            Last packet: {formatAge(lastSeen, nowMs)}
          </span>
        )}
      </div>
    </div>
  )
}

/* ── Communication health badge ────────────────────────────────────── */

function HealthBadge({
  reliability,
  status,
  hasStats,
}: {
  reliability: number
  status: 'good' | 'degraded' | 'poor'
  hasStats: boolean
}) {
  if (!hasStats) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-abyss-600/50 bg-abyss-800/50 px-3 py-1.5">
        <span className="text-[10px] uppercase tracking-wider text-mist-500">Health</span>
        <span className="text-xs font-bold text-mist-500">— No data</span>
      </div>
    )
  }
  const cfg = STATUS_CONFIG[status]
  return (
    <div className="flex items-center gap-2 rounded-lg border border-abyss-600/50 bg-abyss-800/50 px-3 py-1.5">
      <span className="text-[10px] uppercase tracking-wider text-mist-500">Health</span>
      <span className="text-xs font-bold" style={{ color: cfg.color }}>
        {cfg.icon} {cfg.label}
      </span>
      <span className="font-mono text-[10px] text-mist-400">
        {reliability.toFixed(1)}% reliability
      </span>
    </div>
  )
}

/* ── Metric card ───────────────────────────────────────────────────── */

function MetricCard({
  icon,
  label,
  value,
  accent,
}: {
  icon: React.ReactNode
  label: string
  value: number | string
  accent: 'cyan' | 'amber' | 'red'
}) {
  const colors = {
    cyan: {
      border: 'border-signal-600/20 hover:border-signal-600/40',
      icon: 'text-signal-400',
      value: 'text-white',
      glow: 'hover:shadow-[0_0_12px_rgba(31,225,196,0.06)]',
    },
    amber: {
      border: 'border-warning-600/30 hover:border-warning-600/50',
      icon: 'text-warning-400',
      value: 'text-warning-400',
      glow: 'hover:shadow-[0_0_12px_rgba(251,191,36,0.08)]',
    },
    red: {
      border: 'border-critical-600/30 hover:border-critical-600/50',
      icon: 'text-critical-400',
      value: 'text-critical-400',
      glow: 'hover:shadow-[0_0_12px_rgba(239,68,68,0.08)]',
    },
  }[accent]

  return (
    <div
      className={`flex flex-col gap-1 rounded-lg border bg-abyss-900/50 p-3 transition-all duration-200 ${colors.border} ${colors.glow}`}
    >
      <div className="flex items-center gap-1.5">
        <span className={colors.icon}>{icon}</span>
        <span className="text-[10px] font-medium uppercase tracking-wider text-mist-500">
          {label}
        </span>
      </div>
      <span className={`font-mono text-xl font-bold ${colors.value}`}>{value}</span>
    </div>
  )
}

/* ── Packet flow SVG ──────────────────────────────────────────────── */

function PacketFlow({ packets, isConnected }: { packets: AnimatedPacket[]; isConnected: boolean }) {
  const W = 600
  const H = 80
  const ESP_X = 50
  const NET_X = W / 2
  const BACK_X = W - 50
  const LANE_Y = [H * 0.35, H * 0.5, H * 0.65]

  return (
    <div className="relative overflow-hidden rounded-xl border border-abyss-600/40 bg-abyss-950/80">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-[80px] w-full">
        <defs>
          {/* Glow filters */}
          <filter id="glow-cyan" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="glow-red" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="node-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="4" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          {/* Connection line gradient */}
          <linearGradient id="conn-grad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#1fe1c4" stopOpacity="0.5" />
            <stop offset="50%" stopColor="#1fe1c4" stopOpacity="0.15" />
            <stop offset="100%" stopColor="#1fe1c4" stopOpacity="0.5" />
          </linearGradient>

          {/* Pulse gradient for signal waves */}
          <radialGradient id="signal-pulse">
            <stop offset="0%" stopColor="#1fe1c4" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#1fe1c4" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* ── Connection lanes (3 dashed lines) ── */}
        {LANE_Y.map((y, i) => (
          <line
            key={i}
            x1={ESP_X + 24}
            y1={y}
            x2={BACK_X - 24}
            y2={y}
            stroke="url(#conn-grad)"
            strokeWidth="1"
            strokeDasharray="6 4"
            opacity="0.4"
          />
        ))}

        {/* ── Signal wave rings (network area) ── */}
        {[0, 1, 2].map((i) => (
          <circle
            key={`wave-${i}`}
            cx={NET_X}
            cy={H / 2}
            r={14 + i * 10}
            fill="none"
            stroke="#1fe1c4"
            strokeWidth="0.5"
            opacity="0.15"
          >
            <animate
              attributeName="r"
              values={`${14 + i * 10};${20 + i * 10};${14 + i * 10}`}
              dur={`${3 + i * 0.7}s`}
              repeatCount="indefinite"
            />
            <animate
              attributeName="opacity"
              values="0.15;0.05;0.15"
              dur={`${3 + i * 0.7}s`}
              repeatCount="indefinite"
            />
          </circle>
        ))}

        {/* ── Travelling pulse on connection ── */}
        <circle r="2" fill="#1fe1c4" opacity="0.6" filter="url(#glow-cyan)">
          <animateMotion
            dur="2.5s"
            repeatCount="indefinite"
            path={`M ${ESP_X + 24},${H / 2} L ${BACK_X - 24},${H / 2}`}
          />
          <animate
            attributeName="opacity"
            values="0.6;0.2;0.6"
            dur="2.5s"
            repeatCount="indefinite"
          />
        </circle>
        <circle r="1.5" fill="#1fe1c4" opacity="0.4" filter="url(#glow-cyan)">
          <animateMotion
            dur="2.5s"
            repeatCount="indefinite"
            begin="1.25s"
            path={`M ${ESP_X + 24},${H / 2} L ${BACK_X - 24},${H / 2}`}
          />
        </circle>

        {/* ── ESP32 node ── */}
        <g filter="url(#node-glow)">
          <rect
            x={ESP_X - 18}
            y={H / 2 - 12}
            width={36}
            height={24}
            rx={6}
            fill="#0a1524"
            stroke="#1fe1c4"
            strokeWidth="1"
            opacity="0.8"
          />
        </g>
        <text
          x={ESP_X}
          y={H / 2 + 3}
          textAnchor="middle"
          className="fill-signal-400"
          fontSize="8"
          fontWeight="600"
          fontFamily="monospace"
        >
          ESP32
        </text>

        {/* ── Network node ── */}
        <circle
          cx={NET_X}
          cy={H / 2}
          r={14}
          fill="#0a1524"
          stroke="#475569"
          strokeWidth="1"
          opacity="0.6"
        />
        <text
          x={NET_X}
          y={H / 2 + 3}
          textAnchor="middle"
          className="fill-mist-400"
          fontSize="7"
          fontFamily="monospace"
        >
          NET
        </text>

        {/* ── Backend node ── */}
        <g filter="url(#node-glow)">
          <rect
            x={BACK_X - 18}
            y={H / 2 - 12}
            width={36}
            height={24}
            rx={6}
            fill="#0a1524"
            stroke="#1fe1c4"
            strokeWidth="1"
            opacity="0.8"
          />
        </g>
        <text
          x={BACK_X}
          y={H / 2 + 3}
          textAnchor="middle"
          className="fill-signal-400"
          fontSize="8"
          fontWeight="600"
          fontFamily="monospace"
        >
          BACKEND
        </text>

        {/* ── Animated packets ── */}
        {packets.map((p) => {
          const x = ESP_X + 24 + p.progress * (BACK_X - ESP_X - 48)
          const baseY = LANE_Y[p.lane] ?? H / 2
          const y = p.lost ? baseY + (p.progress > 0.4 ? (p.progress - 0.4) * 60 : 0) : baseY
          const color = p.lost ? '#ef4444' : '#1fe1c4'
          const filt = p.lost ? 'url(#glow-red)' : 'url(#glow-cyan)'
          const opacity = p.lost ? p.fadeOut * 0.9 : 0.85

          return (
            <g key={p.id}>
              <circle cx={x} cy={y} r={3.5} fill={color} filter={filt} opacity={opacity} />
              {/* Trail */}
              {!p.lost && p.progress > 0.02 && (
                <line
                  x1={x - 8}
                  y1={y}
                  x2={x}
                  y2={y}
                  stroke={color}
                  strokeWidth="1.5"
                  opacity={opacity * 0.3}
                  strokeLinecap="round"
                />
              )}
              {/* Lost × mark */}
              {p.lost && p.fadeOut < 0.7 && p.fadeOut > 0.1 && (
                <text
                  x={x}
                  y={y - 7}
                  textAnchor="middle"
                  fontSize="9"
                  fill="#ef4444"
                  opacity={p.fadeOut}
                >
                  ✕
                </text>
              )}
            </g>
          )
        })}

        {/* ── Disconnected overlay ── */}
        {!isConnected && (
          <g>
            <rect x={0} y={0} width={W} height={H} fill="#030a13" opacity="0.7" />
            <text
              x={W / 2}
              y={H / 2 - 4}
              textAnchor="middle"
              fill="#ef4444"
              fontSize="10"
              fontFamily="monospace"
              fontWeight="600"
            >
              ✕ TELEMETRY LOST
            </text>
            <text
              x={W / 2}
              y={H / 2 + 10}
              textAnchor="middle"
              fill="#64748b"
              fontSize="8"
              fontFamily="monospace"
            >
              Awaiting telemetry stream…
            </text>
          </g>
        )}
      </svg>
    </div>
  )
}

/* ── Packet loss graph ────────────────────────────────────────────── */

function PacketLossGraph({
  history,
  lossPct,
  isConnected,
}: {
  history: GraphPoint[]
  lossPct: number
  isConnected: boolean
}) {
  const W = 600
  const H = 160
  const PAD = { top: 20, right: 16, bottom: 26, left: 44 }
  const plotW = W - PAD.left - PAD.right
  const plotH = H - PAD.top - PAD.bottom

  const displayData = history.slice(-40)

  // Dynamic Y-axis: floor at 5%, expand in clean steps
  const rawMax = Math.max(0, ...displayData.map((d) => d.lossPct))
  const maxLoss = (() => {
    if (rawMax <= 5) return 5
    if (rawMax <= 10) return 10
    if (rawMax <= 25) return 25
    if (rawMax <= 50) return 50
    return 100
  })()

  const pts = displayData.map((d, i) => ({
    x: PAD.left + (i / Math.max(1, displayData.length - 1)) * plotW,
    y: PAD.top + plotH - (d.lossPct / maxLoss) * plotH,
    d,
  }))

  const lineD = smoothPath(pts)
  const lastPt = pts[pts.length - 1]
  const firstPt = pts[0]

  const areaD =
    lastPt && firstPt
      ? `${lineD} L ${lastPt.x.toFixed(1)} ${PAD.top + plotH} L ${firstPt.x.toFixed(1)} ${PAD.top + plotH} Z`
      : ''

  // Y-axis ticks — clean round numbers
  const yTicks = (() => {
    const count = 4
    const step = maxLoss / count
    return Array.from({ length: count + 1 }, (_, i) => step * i)
  })()

  // Find indices where packet loss actually occurred (loss > 0)
  const lossEvents = pts.filter((p) => p.d.lossPct > 0)

  const graphColor = lossPct > 20 ? '#ef4444' : lossPct > 5 ? '#fbbf24' : '#1fe1c4'
  const areaGradId =
    lossPct > 20 ? 'graph-area-red' : lossPct > 5 ? 'graph-area-amber' : 'graph-area-cyan'

  return (
    <div className="relative overflow-hidden rounded-xl border border-abyss-600/40 bg-abyss-950/80 p-3">
      {/* ── Header ── */}
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-semibold uppercase tracking-widest text-mist-400">
            Packet Loss — Live
          </span>
          {/* Live indicator dot */}
          {isConnected && (
            <span className="relative flex h-1.5 w-1.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-signal-400 opacity-50" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-signal-500" />
            </span>
          )}
        </div>

        {/* Current value badge */}
        <div
          className="flex items-center gap-2 rounded-md border px-2.5 py-1 transition-colors duration-300"
          style={{
            borderColor: isConnected ? `${graphColor}33` : '#ef444433',
            background: isConnected ? `${graphColor}0d` : '#ef44440d',
          }}
        >
          <span className="text-[9px] uppercase tracking-wider text-mist-500">Current</span>
          <span
            className="font-mono text-sm font-bold tabular-nums"
            style={{ color: isConnected ? graphColor : '#ef4444' }}
          >
            {isConnected ? `${lossPct.toFixed(1)}%` : '—'}
          </span>
          <span
            className="text-[8px] font-semibold uppercase tracking-wider"
            style={{ color: isConnected ? graphColor : '#ef4444' }}
          >
            {isConnected ? 'LIVE' : 'LOST'}
          </span>
        </div>
      </div>

      {/* ── SVG Graph ── */}
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height: 160 }}>
        <defs>
          {/* Area gradients */}
          <linearGradient id="graph-area-cyan" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#1fe1c4" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#1fe1c4" stopOpacity="0.01" />
          </linearGradient>
          <linearGradient id="graph-area-amber" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#fbbf24" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#fbbf24" stopOpacity="0.01" />
          </linearGradient>
          <linearGradient id="graph-area-red" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ef4444" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#ef4444" stopOpacity="0.01" />
          </linearGradient>

          {/* Line glow filter */}
          <filter id="line-glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="3" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          {/* Live dot glow */}
          <filter id="live-glow" x="-100%" y="-100%" width="300%" height="300%">
            <feGaussianBlur stdDeviation="4" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* ── Background grid ── */}
        {yTicks.map((tick, i) => {
          const y = PAD.top + plotH - (tick / maxLoss) * plotH
          return (
            <g key={`y-${i}`}>
              <line
                x1={PAD.left}
                y1={y}
                x2={W - PAD.right}
                y2={y}
                stroke="#0f2035"
                strokeWidth="1"
              />
              <text
                x={PAD.left - 6}
                y={y + 3.5}
                textAnchor="end"
                fill="#3d5577"
                fontSize="8"
                fontFamily="monospace"
              >
                {tick.toFixed(0)}%
              </text>
            </g>
          )
        })}

        {/* ── Bottom axis line ── */}
        <line
          x1={PAD.left}
          y1={PAD.top + plotH}
          x2={W - PAD.right}
          y2={PAD.top + plotH}
          stroke="#0f2035"
          strokeWidth="1"
        />

        {/* ── Packet-loss event markers ── */}
        {lossEvents.map((ep, i) => (
          <g key={`evt-${i}`}>
            <line
              x1={ep.x}
              y1={ep.y}
              x2={ep.x}
              y2={PAD.top + plotH}
              stroke={graphColor}
              strokeWidth="0.5"
              strokeDasharray="2 2"
              opacity="0.3"
            />
            <circle cx={ep.x} cy={ep.y} r="2.5" fill={graphColor} opacity="0.5" />
          </g>
        ))}

        {/* ── Area fill ── */}
        {areaD && (
          <path d={areaD} fill={`url(#${areaGradId})`} className="transition-all duration-500" />
        )}

        {/* ── Line glow (wider, soft) ── */}
        {lineD && (
          <path
            d={lineD}
            fill="none"
            stroke={graphColor}
            strokeWidth="4"
            opacity="0.12"
            filter="url(#line-glow)"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        )}

        {/* ── Main line ── */}
        {lineD && (
          <path
            d={lineD}
            fill="none"
            stroke={graphColor}
            strokeWidth="1.5"
            strokeLinejoin="round"
            strokeLinecap="round"
            className="transition-all duration-300"
          />
        )}

        {/* ── Live data point ── */}
        {lastPt && isConnected && (
          <g>
            {/* Outer pulse ring */}
            <circle cx={lastPt.x} cy={lastPt.y} r="6" fill={graphColor} opacity="0.12">
              <animate attributeName="r" values="6;12;6" dur="2.5s" repeatCount="indefinite" />
              <animate
                attributeName="opacity"
                values="0.12;0.02;0.12"
                dur="2.5s"
                repeatCount="indefinite"
              />
            </circle>
            {/* Middle ring */}
            <circle cx={lastPt.x} cy={lastPt.y} r="4" fill={graphColor} opacity="0.15">
              <animate
                attributeName="opacity"
                values="0.15;0.06;0.15"
                dur="2.5s"
                repeatCount="indefinite"
              />
            </circle>
            {/* Core dot */}
            <circle cx={lastPt.x} cy={lastPt.y} r="3" fill={graphColor} filter="url(#live-glow)" />
            {/* Bright center */}
            <circle cx={lastPt.x} cy={lastPt.y} r="1.2" fill="#fff" opacity="0.9" />
            {/* Value label */}
            <text
              x={lastPt.x}
              y={lastPt.y - 10}
              textAnchor="middle"
              fill={graphColor}
              fontSize="8"
              fontFamily="monospace"
              fontWeight="600"
            >
              {lossPct.toFixed(1)}%
            </text>
          </g>
        )}

        {/* ── Communication-lost indicator on graph ── */}
        {!isConnected && pts.length > 0 && lastPt && (
          <g>
            {/* Vertical dashed red line at last known data point */}
            <line
              x1={lastPt.x}
              y1={PAD.top}
              x2={lastPt.x}
              y2={PAD.top + plotH}
              stroke="#ef4444"
              strokeWidth="1"
              strokeDasharray="4 3"
              opacity="0.5"
            />
            {/* Red tinted overlay on the right side */}
            <rect
              x={lastPt.x}
              y={PAD.top}
              width={W - PAD.right - lastPt.x}
              height={plotH}
              fill="#ef4444"
              opacity="0.04"
            />
            {/* LOST label */}
            <text
              x={Math.min(lastPt.x + 8, W - PAD.right - 30)}
              y={PAD.top + 14}
              fill="#ef4444"
              fontSize="8"
              fontFamily="monospace"
              fontWeight="600"
              opacity="0.8"
            >
              TELEMETRY LOST
            </text>
            <text
              x={Math.min(lastPt.x + 8, W - PAD.right - 30)}
              y={PAD.top + 24}
              fill="#ef4444"
              fontSize="7"
              fontFamily="monospace"
              opacity="0.5"
            >
              {new Date().toLocaleTimeString()}
            </text>
          </g>
        )}

        {/* ── X-axis time labels ── */}
        {pts.length > 1 &&
          [0, Math.floor(pts.length / 3), Math.floor((pts.length * 2) / 3), pts.length - 1].map(
            (idx) => {
              const pt = pts[idx]
              const td = displayData[idx]
              if (!pt || !td) return null
              return (
                <text
                  key={idx}
                  x={pt.x}
                  y={H - 8}
                  textAnchor="middle"
                  fill="#3d5577"
                  fontSize="7"
                  fontFamily="monospace"
                >
                  {formatTime(td.timestamp)}
                </text>
              )
            },
          )}

        {/* ── Empty state ── */}
        {displayData.length === 0 && (
          <g>
            <text
              x={W / 2}
              y={H / 2 - 6}
              textAnchor="middle"
              fill="#3d5577"
              fontSize="10"
              fontFamily="monospace"
            >
              Awaiting telemetry stream…
            </text>
            <text
              x={W / 2}
              y={H / 2 + 8}
              textAnchor="middle"
              fill="#2a3f5f"
              fontSize="8"
              fontFamily="monospace"
            >
              Data will appear once ESP32 packets arrive
            </text>
          </g>
        )}
      </svg>
    </div>
  )
}

/* ── Communication health side panel ──────────────────────────────── */

function CommHealthPanel({
  reliability,
  stats,
}: {
  reliability: number
  stats: PacketLossStats | undefined
}) {
  const status = getStatus(100 - reliability)
  const cfg = STATUS_CONFIG[status]

  const segments = 20
  const filled = Math.round((reliability / 100) * segments)

  // Without a stats payload there is no measured reliability. An empty ring
  // labelled 100% would imply a flawless link, so state "No data" instead.
  if (stats == null) {
    return (
      <div className="flex flex-col gap-3 rounded-xl border border-abyss-600/40 bg-abyss-950/80 p-3">
        <span className="text-[10px] font-semibold uppercase tracking-widest text-mist-400">
          Comm Health
        </span>
        <div className="flex flex-col items-center gap-1 py-3">
          <span className="font-mono text-xs text-mist-500">No data</span>
          <span className="text-[8px] text-mist-500">awaiting packet-loss telemetry</span>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-abyss-600/40 bg-abyss-950/80 p-3">
      <span className="text-[10px] font-semibold uppercase tracking-widest text-mist-400">
        Comm Health
      </span>

      {/* Reliability ring */}
      <div className="flex flex-col items-center gap-2">
        <div className="relative h-16 w-16">
          <svg viewBox="0 0 36 36" className="h-full w-full -rotate-90">
            <circle cx="18" cy="18" r="15" fill="none" stroke="#172c4d" strokeWidth="3" />
            <circle
              cx="18"
              cy="18"
              r="15"
              fill="none"
              stroke={cfg.color}
              strokeWidth="3"
              strokeDasharray={`${(reliability / 100) * 94.25} 94.25`}
              strokeLinecap="round"
              opacity="0.9"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="font-mono text-sm font-bold text-white">{reliability.toFixed(0)}</span>
            <span className="text-[8px] text-mist-500">% reliability</span>
          </div>
        </div>
        <span
          className="rounded-full px-2 py-0.5 text-[10px] font-semibold"
          style={{ color: cfg.color, background: `${cfg.color}1a` }}
        >
          {cfg.icon} {cfg.label}
        </span>
      </div>

      {/* Bar segments */}
      <div className="flex gap-[2px]">
        {Array.from({ length: segments }).map((_, i) => (
          <div
            key={i}
            className="h-1 flex-1 rounded-full transition-colors duration-500"
            style={{
              background:
                i < filled ? (i < segments * 0.6 ? cfg.color : `${cfg.color}99`) : '#172c4d',
            }}
          />
        ))}
      </div>

      {/* Quick stats */}
      <div className="flex flex-col gap-1 text-[10px]">
        <div className="flex justify-between">
          <span className="text-mist-500">Window</span>
          <span className="font-mono text-mist-400">{stats?.windowS ?? 60}s</span>
        </div>
        <div className="flex justify-between">
          <span className="text-mist-500">Seq range</span>
          <span className="font-mono text-mist-400">
            {stats?.minSequence != null && stats?.maxSequence != null
              ? `${stats.minSequence}–${stats.maxSequence}`
              : '—'}
          </span>
        </div>
      </div>
    </div>
  )
}
