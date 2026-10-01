import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCommTestStatus } from '@/hooks/useCommTestStatus'
import { apiClient } from '@/lib/apiClient'
import { HARDWARE_DEVICE_ID, type CommTestStatus, type PacketLossStats } from '@/types/hardware'

/* ------------------------------------------------------------------ */
/*  Reduced-motion preference (local — not exported, see react-refresh) */
/* ------------------------------------------------------------------ */

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(
    () =>
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const onChange = (): void => setReduced(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return reduced
}

/* ------------------------------------------------------------------ */
/*  Animated packet travelling ESP32 → antenna → BACKEND                */
/* ------------------------------------------------------------------ */

interface AntennaPacket {
  id: number
  lost: boolean
  progress: number
  fadeOut: number
  /** Progress value at which a lost packet dies (0.35–0.75, randomised). */
  failAt: number
}

/* ------------------------------------------------------------------ */
/*  Scene geometry                                                      */
/* ------------------------------------------------------------------ */

const W = 720
const H = 190
const LINK_Y = 120
const ESP_EDGE_X = 104
const BACK_EDGE_X = 616
const ANT_LEFT_X = 336
const ANT_RIGHT_X = 384
const SEG1_MID_X = (ESP_EDGE_X + ANT_LEFT_X) / 2 // ≈ 220
const SEG2_MID_X = (ANT_RIGHT_X + BACK_EDGE_X) / 2 // ≈ 500

// Lattice tower
const TOWER_CX = 360
const BASE_Y = 160
const TOP_Y = 58
const BRACE_YS = [150, 130, 110, 90, 70]

function legX(side: 'L' | 'R', y: number): number {
  const t = (BASE_Y - y) / (BASE_Y - TOP_Y)
  const bottom = side === 'L' ? 346 : 374
  const top = side === 'L' ? 357 : 363
  return bottom + (top - bottom) * t
}

/* ------------------------------------------------------------------ */
/*  Component                                                           */
/* ------------------------------------------------------------------ */

/**
 * Communication TEST MODE control — injects a controlled telemetry-channel
 * failure at the BACKEND ingestion boundary (POST /hardware/comm-test/start).
 *
 * The scene is interactive: clicking the antenna tower starts the simulation.
 * Nothing is faked client-side — the ESP32 keeps sending, the backend stops
 * delivering those packets to the receiving pipeline, and every counter,
 * graph point, health transition and voice alert on this page is produced by
 * the existing packet-loss detection reacting to the injected gap.
 */
export function CommTestPanel() {
  const queryClient = useQueryClient()
  const reducedMotion = usePrefersReducedMotion()

  const statusQuery = useCommTestStatus()

  // REAL loss percentage drives particle failure probability — same shared
  // query key as every other consumer on this page.
  const statsQuery = useQuery({
    queryKey: ['packet-loss', HARDWARE_DEVICE_ID],
    queryFn: () =>
      apiClient.get<PacketLossStats>('/api/v1/hardware/packet-loss', {
        device_id: HARDWARE_DEVICE_ID,
        window: 60,
      }),
    refetchInterval: 2000,
  })

  const startMutation = useMutation({
    mutationFn: () =>
      apiClient.post<CommTestStatus>('/api/v1/hardware/comm-test/start', {
        device_id: HARDWARE_DEVICE_ID,
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['comm-test'] }),
  })
  const stopMutation = useMutation({
    mutationFn: () => apiClient.post<CommTestStatus>('/api/v1/hardware/comm-test/stop', {}),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['comm-test'] }),
  })

  const active = statusQuery.data?.active ?? false
  const dropped = statusQuery.data?.droppedPackets ?? 0
  const busy = startMutation.isPending || stopMutation.isPending
  const isConnected = statsQuery.data?.isConnected ?? false
  const lossPct = statsQuery.data?.packetLossPct ?? 0

  const broken = active || !isConnected
  const live = !broken

  // ── Particle animation (mirrors PacketFlow's JS-driven pattern) ──
  const [packets, setPackets] = useState<AntennaPacket[]>([])
  const packetIdRef = useRef(0)

  useEffect(() => {
    if (!live || reducedMotion) return
    const spawn = setInterval(() => {
      const isLost = Math.random() * 100 < lossPct
      setPackets((prev) => {
        const next = [
          ...prev,
          {
            id: ++packetIdRef.current,
            lost: isLost,
            progress: 0,
            fadeOut: 1,
            failAt: 0.35 + Math.random() * 0.4,
          },
        ]
        return next.length > 20 ? next.slice(-20) : next
      })
    }, 850)
    const tick = setInterval(() => {
      setPackets((prev) =>
        prev
          .map((p) => {
            const next = { ...p, progress: p.progress + 0.0125 }
            if (p.lost && next.progress > p.failAt) {
              next.fadeOut = Math.max(0, next.fadeOut - 0.05)
            }
            return next
          })
          .filter((p) => p.progress < 1 && p.fadeOut > 0.01),
      )
    }, 30)
    return () => {
      clearInterval(spawn)
      clearInterval(tick)
    }
  }, [live, reducedMotion, lossPct])

  return (
    <div
      className={`flex flex-col gap-3 rounded-xl border p-3 transition-colors duration-300 ${
        active
          ? 'border-critical-600/50 bg-critical-500/[0.04]'
          : 'border-abyss-600/40 bg-abyss-950/80'
      }`}
    >
      {/* ── Header ── */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-semibold uppercase tracking-widest text-mist-400">
            Communication Test
          </span>
          <span className="rounded border border-warning-600/40 bg-warning-500/10 px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest text-warning-400">
            Test Mode
          </span>
        </div>

        {/* Status line */}
        <div className="flex items-center gap-2">
          <span className="relative flex h-2 w-2">
            {active && (
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-critical-400 opacity-50" />
            )}
            <span
              className={`relative inline-flex h-2 w-2 rounded-full ${
                active ? 'bg-critical-500' : 'bg-signal-500'
              }`}
            />
          </span>
          <span
            className={`text-[10px] font-bold uppercase tracking-wider ${
              active ? 'text-critical-400' : 'text-signal-400'
            }`}
          >
            {active ? 'Simulation Active' : 'Live Communication'}
          </span>
        </div>
      </div>

      <p className="text-[11px] leading-relaxed text-mist-500">
        Test the communication-loss detection without disconnecting hardware. The ESP32 stays
        connected — telemetry delivery is suppressed at the backend so the real packet-loss pipeline
        reacts.
      </p>

      {/* ── Interactive antenna scene ── */}
      <div className="relative overflow-hidden rounded-xl border border-abyss-600/40 bg-abyss-950/80">
        <AntennaScene
          packets={packets}
          live={live}
          brokenFromTest={active}
          reducedMotion={reducedMotion}
        />

        {/* Invisible-but-focusable click target over the tower */}
        <button
          type="button"
          onClick={() => startMutation.mutate()}
          disabled={busy || active}
          aria-label="Simulate communication loss"
          title={
            active ? 'Simulation active — restore below' : 'Click to simulate communication failure'
          }
          className="group absolute cursor-pointer rounded-lg outline-none transition-colors hover:bg-signal-500/[0.06] focus-visible:bg-signal-500/[0.06] focus-visible:ring-2 focus-visible:ring-signal-400/60 disabled:cursor-not-allowed disabled:hover:bg-transparent"
          style={{ left: '44.4%', top: '10.5%', width: '11.1%', height: '79%' }}
        >
          <span className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 -translate-x-1/2 whitespace-nowrap rounded-md border border-abyss-600 bg-abyss-900 px-2 py-1 text-[10px] font-medium text-mist-300 opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100">
            Click to simulate communication failure
          </span>
        </button>
      </div>

      {/* ── Control row ── */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        {active ? (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => stopMutation.mutate()}
              className="rounded-md border border-signal-600/40 bg-signal-500/10 px-3 py-1.5 text-xs font-semibold text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
            >
              RESTORE COMMUNICATION
            </button>
            <span className="font-mono text-[10px] text-critical-400">
              {dropped} packet{dropped === 1 ? '' : 's'} blocked by simulation
            </span>
          </>
        ) : (
          <span className="text-[10px] leading-relaxed text-mist-600">
            Click the antenna above to inject a channel failure at the communication layer only.
            Sensors, LEDs, buzzer and hardware commands are never affected.
          </span>
        )}
      </div>
    </div>
  )
}

/* ================================================================== */
/*  Antenna scene SVG                                                   */
/* ================================================================== */

function AntennaScene({
  packets,
  live,
  brokenFromTest,
  reducedMotion,
}: {
  packets: AntennaPacket[]
  live: boolean
  brokenFromTest: boolean
  reducedMotion: boolean
}) {
  const linkStroke = live ? 'url(#ant-link-grad)' : '#334155'
  const beaconColor = live ? '#1fe1c4' : '#ef4444'

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-[190px] w-full"
      role="img"
      aria-label={
        live
          ? 'Telemetry link healthy: ESP32 to backend via relay antenna'
          : brokenFromTest
            ? 'Simulated channel failure: telemetry link interrupted'
            : 'Telemetry lost: awaiting ESP32 stream'
      }
    >
      <defs>
        <filter id="ant-glow-cyan" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <filter id="ant-glow-red" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <linearGradient id="ant-link-grad" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#1fe1c4" stopOpacity="0.5" />
          <stop offset="50%" stopColor="#1fe1c4" stopOpacity="0.15" />
          <stop offset="100%" stopColor="#1fe1c4" stopOpacity="0.5" />
        </linearGradient>
      </defs>

      {/* ── Ground line ── */}
      <line x1={290} y1={162} x2={430} y2={162} stroke="#172c4d" strokeWidth="1.5" />

      {/* ── Link lines ── */}
      <line
        x1={ESP_EDGE_X}
        y1={LINK_Y}
        x2={ANT_LEFT_X}
        y2={LINK_Y}
        stroke={linkStroke}
        strokeWidth="1"
        strokeDasharray="6 4"
        opacity={live ? 0.45 : 0.3}
      />
      <line
        x1={ANT_RIGHT_X}
        y1={LINK_Y}
        x2={BACK_EDGE_X}
        y2={LINK_Y}
        stroke={linkStroke}
        strokeWidth="1"
        strokeDasharray="6 4"
        opacity={live ? 0.45 : 0.3}
      />
      {!live && (
        <>
          <text
            x={SEG1_MID_X}
            y={LINK_Y + 4}
            textAnchor="middle"
            fontSize="11"
            fill="#ef4444"
            fontWeight="700"
          >
            ✕
          </text>
          <text
            x={SEG2_MID_X}
            y={LINK_Y + 4}
            textAnchor="middle"
            fontSize="11"
            fill="#ef4444"
            fontWeight="700"
          >
            ✕
          </text>
        </>
      )}
      {/* Segment labels */}
      <text
        x={SEG1_MID_X}
        y={LINK_Y - 8}
        textAnchor="middle"
        fontSize="6"
        fontFamily="monospace"
        fill="#3d5577"
      >
        RF LINK
      </text>
      <text
        x={SEG2_MID_X}
        y={LINK_Y - 8}
        textAnchor="middle"
        fontSize="6"
        fontFamily="monospace"
        fill="#3d5577"
      >
        UPLINK
      </text>

      {/* ── Travelling packets (behind tower/nodes) ── */}
      {packets.map((p) => {
        const x = ESP_EDGE_X + p.progress * (BACK_EDGE_X - ESP_EDGE_X)
        const dying = p.lost && p.progress > p.failAt
        const color = dying ? '#ef4444' : '#1fe1c4'
        const filt = dying ? 'url(#ant-glow-red)' : 'url(#ant-glow-cyan)'
        const opacity = dying ? p.fadeOut * 0.9 : 0.85
        return (
          <g key={p.id}>
            <circle cx={x} cy={LINK_Y} r={3} fill={color} filter={filt} opacity={opacity} />
            {!dying && p.progress > 0.02 && (
              <line
                x1={x - 8}
                y1={LINK_Y}
                x2={x}
                y2={LINK_Y}
                stroke={color}
                strokeWidth="1.5"
                opacity={opacity * 0.3}
                strokeLinecap="round"
              />
            )}
            {dying && p.fadeOut < 0.7 && (
              <text
                x={x}
                y={LINK_Y - 7}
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

      {/* ── Signal rings emanating from antenna head ── */}
      {live &&
        !reducedMotion &&
        [0, 1, 2].map((i) => (
          <circle
            key={`ring-${i}`}
            cx={TOWER_CX}
            cy={44}
            r={8}
            fill="none"
            stroke="#1fe1c4"
            strokeWidth="0.75"
          >
            <animate
              attributeName="r"
              values="8;30"
              dur="2.4s"
              begin={`${i * 0.8}s`}
              repeatCount="indefinite"
            />
            <animate
              attributeName="opacity"
              values="0.35;0"
              dur="2.4s"
              begin={`${i * 0.8}s`}
              repeatCount="indefinite"
            />
          </circle>
        ))}

      {/* ── ESP32 sensor node ── */}
      <rect
        x={32}
        y={98}
        width={72}
        height={44}
        rx={6}
        fill="#0a1524"
        stroke={live ? '#1fe1c4' : '#475569'}
        strokeWidth="1"
        opacity="0.85"
      />
      <text
        x={68}
        y={117}
        textAnchor="middle"
        fontSize="9"
        fontWeight="700"
        fontFamily="monospace"
        fill={live ? '#1fe1c4' : '#64748b'}
      >
        ESP32
      </text>
      <text x={68} y={131} textAnchor="middle" fontSize="6" fontFamily="monospace" fill="#3d5577">
        SENSOR NODE
      </text>

      {/* ── BACKEND node ── */}
      <rect
        x={616}
        y={98}
        width={72}
        height={44}
        rx={6}
        fill="#0a1524"
        stroke={live ? '#1fe1c4' : '#475569'}
        strokeWidth="1"
        opacity="0.85"
      />
      <text
        x={652}
        y={117}
        textAnchor="middle"
        fontSize="9"
        fontWeight="700"
        fontFamily="monospace"
        fill={live ? '#1fe1c4' : '#64748b'}
      >
        BACKEND
      </text>
      <text x={652} y={131} textAnchor="middle" fontSize="6" fontFamily="monospace" fill="#3d5577">
        FUSION CORE
      </text>

      {/* ── Lattice antenna tower ── */}
      <g>
        {/* Ground pads */}
        <rect x={340} y={158} width={12} height={4} fill="#172c4d" />
        <rect x={368} y={158} width={12} height={4} fill="#172c4d" />

        {/* Legs */}
        <line x1={346} y1={BASE_Y} x2={357} y2={TOP_Y} stroke="#475569" strokeWidth="1.5" />
        <line x1={374} y1={BASE_Y} x2={363} y2={TOP_Y} stroke="#475569" strokeWidth="1.5" />

        {/* Horizontal ties */}
        {BRACE_YS.map((y) => (
          <line
            key={`tie-${y}`}
            x1={legX('L', y)}
            y1={y}
            x2={legX('R', y)}
            y2={y}
            stroke="#334155"
            strokeWidth="0.75"
            opacity="0.7"
          />
        ))}

        {/* Zigzag cross-braces */}
        {BRACE_YS.slice(0, -1).map((y, i) => {
          const yNext = BRACE_YS[i + 1]
          if (yNext === undefined) return null
          const fromSide = i % 2 === 0 ? 'L' : 'R'
          const toSide = i % 2 === 0 ? 'R' : 'L'
          return (
            <line
              key={`brace-${y}`}
              x1={legX(fromSide, y)}
              y1={y}
              x2={legX(toSide, yNext)}
              y2={yNext}
              stroke="#475569"
              strokeWidth="0.75"
              opacity="0.8"
            />
          )
        })}

        {/* Head platform */}
        <rect
          x={352}
          y={50}
          width={16}
          height={8}
          rx={1.5}
          fill="#172c4d"
          stroke="#475569"
          strokeWidth="0.75"
        />

        {/* Dipoles */}
        <line x1={352} y1={54} x2={344} y2={46} stroke="#475569" strokeWidth="1" />
        <line x1={368} y1={54} x2={376} y2={46} stroke="#475569" strokeWidth="1" />

        {/* Mast tip + beacon */}
        <line x1={TOWER_CX} y1={50} x2={TOWER_CX} y2={46} stroke="#475569" strokeWidth="1" />
        {live && !reducedMotion && (
          <circle cx={TOWER_CX} cy={42} r={4} fill="none" stroke={beaconColor} strokeWidth="0.75">
            <animate attributeName="r" values="4;9" dur="1.6s" repeatCount="indefinite" />
            <animate attributeName="opacity" values="0.5;0" dur="1.6s" repeatCount="indefinite" />
          </circle>
        )}
        <circle
          cx={TOWER_CX}
          cy={42}
          r={2.5}
          fill={beaconColor}
          filter={live ? 'url(#ant-glow-cyan)' : 'url(#ant-glow-red)'}
        />
      </g>

      {/* ── Broken-state caption ── */}
      {!live && (
        <text
          x={TOWER_CX}
          y={178}
          textAnchor="middle"
          fontSize="7"
          fontFamily="monospace"
          fontWeight="600"
          fill="#ef4444"
        >
          {brokenFromTest ? 'SIMULATED CHANNEL FAILURE' : 'AWAITING TELEMETRY'}
        </text>
      )}
    </svg>
  )
}
