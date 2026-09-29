import { useEffect, useRef, useState } from 'react'
import { shortestAngleDelta } from '@/lib/attitude'
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion'

/**
 * Operational ocean view for The Watch.
 *
 * The vessel orientation is controlled EXCLUSIVELY by live physical sensors:
 *   - QMC5883L heading  → compass rotation (yaw)
 *   - MPU6050 roll/pitch → subtle attitude (lean/foreshortening)
 *
 * There is NO automatic/decorative motion of the vessel. Sensor noise is
 * suppressed with a deadband + accumulated-delta filter; changes below the
 * deadband never move the ship, so a stationary sensor produces a stationary
 * ship. Angles are unwrapped so 359°→1° takes the short path instead of
 * spinning backwards. If telemetry stops (or sends invalid values) the ship
 * FREEZES at its last valid orientation — it never keeps moving on its own.
 *
 * AXIS MAPPING (documented per Phase 1 requirement):
 * The firmware reads QMC5883L registers in wire order (X, Z, Y) and
 * reassembles them into output fields (X, Y, Z) in physical units (µT).
 * No additional rotation is needed — the firmware already accounts for the
 * register wire order. The heading is computed as atan2(mf.y, mf.x).
 *
 * FILTERING:
 * - Heading: plausibility gate → sliding-window circular median (window=7)
 *   → accumulated-delta deadband (8°) → shortest-path unwrap.
 *   The wider deadband (8° vs typical 2-3°) is required because the
 *   uncalibrated QMC5883L exhibits slow hard-iron drift that would
 *   accumulate through a tighter deadband.
 * - Roll/Pitch: accumulated-delta deadband (0.4°) for sensor noise.
 *
 * STALENESS:
 * If telemetry was received >10s ago, the vessel freezes and a STALE
 * indicator is shown. The vessel never continues moving without fresh data.
 */

const CX = 320
const CY = 200

/** Changes smaller than this are treated as sensor noise (degrees). */
const ATTITUDE_DEADBAND = 0.4
/**
 * Heading noise on the uncalibrated magnetometer is large (tens of degrees of
 * spike between samples), so the raw value is first reduced with a circular
 * MEDIAN over a sliding window (robust to spikes), then a deadband suppresses
 * residual wander. The 8° deadband is wider than typical because the
 * uncalibrated QMC5883L exhibits consistent hard-iron drift that would
 * accumulate through a tighter band. Genuine rotation shifts every sample in
 * the window and passes both stages promptly.
 */
const HEADING_WINDOW = 7
const HEADING_DEADBAND = 8
const MAX_ROLL_LEAN = 12 // visual clamp for the roll lean effect

function tickPoints(): Array<{ x1: number; y1: number; x2: number; y2: number; major: boolean }> {
  const pts: Array<{ x1: number; y1: number; x2: number; y2: number; major: boolean }> = []
  const R_OUT = 150
  for (let deg = 0; deg < 360; deg += 15) {
    const rad = (deg * Math.PI) / 180
    const major = deg % 45 === 0
    const len = major ? 12 : 6
    pts.push({
      x1: CX + Math.sin(rad) * (R_OUT - len),
      y1: CY - Math.cos(rad) * (R_OUT - len),
      x2: CX + Math.sin(rad) * R_OUT,
      y2: CY - Math.cos(rad) * R_OUT,
      major,
    })
  }
  return pts
}

const TICKS = tickPoints()

/** Circular median: sample minimising total shortest angular distance. */
function circularMedian(angles: number[]): number {
  let best = angles[0]!
  let bestSum = Infinity
  for (const cand of angles) {
    let sum = 0
    for (const a of angles) {
      sum += Math.abs(((a - cand + 540) % 360) - 180)
    }
    if (sum < bestSum) {
      bestSum = sum
      best = cand
    }
  }
  return best
}

/**
 * Heading pipeline: plausibility gate (byte-swap corruption / sensor failure
 * produce physically impossible inter-sample jumps — freeze instead of
 * displaying them) → sliding-window circular median (spike rejection) →
 * accumulated-delta deadband (wander suppression) → shortest-path unwrap.
 * Invalid/null input freezes the ship at its last valid orientation.
 */
function useStableHeading(raw: number | null): { heading: number | null; reliable: boolean } {
  const [display, setDisplay] = useState<number | null>(null)
  const [reliable, setReliable] = useState(true)
  const windowRef = useRef<number[]>([])
  const prevRawRef = useRef<number | null>(null)
  const prevMedianRef = useRef<number | null>(null)
  const pendingRef = useRef(0)
  const jumpCountRef = useRef(0)
  const cleanStreakRef = useRef(0)

  useEffect(() => {
    if (raw == null || !Number.isFinite(raw)) return // freeze — never keep moving

    // Plausibility gate: a handheld rotation cannot produce >90° jumps on
    // consecutive telemetry samples; corrupt data does it constantly.
    // Hysteresis: trips after 2 bad deltas, recovers only after a sustained
    // clean streak, so flickering corruption cannot keep re-qualifying.
    const prevRaw = prevRawRef.current
    prevRawRef.current = raw
    if (prevRaw != null) {
      if (Math.abs(shortestAngleDelta(prevRaw, raw)) > 90) {
        jumpCountRef.current += 1
        cleanStreakRef.current = 0
      } else {
        cleanStreakRef.current += 1
        if (cleanStreakRef.current >= 5 && jumpCountRef.current > 0) {
          jumpCountRef.current -= 1
          cleanStreakRef.current = 0
        }
      }
      const nowReliable = jumpCountRef.current < 2
      setReliable((r) => (r === nowReliable ? r : nowReliable))
      if (!nowReliable) return // freeze ship while signal is implausible
    }

    const win = windowRef.current
    win.push(raw)
    if (win.length > HEADING_WINDOW) win.shift()
    // First fix only once the signal has proven stable for a few samples.
    if (prevMedianRef.current == null) {
      if (win.length < 3 || jumpCountRef.current > 0) return
      const median = circularMedian(win)
      prevMedianRef.current = median
      setDisplay(median)
      return
    }
    const median = circularMedian(win)
    const prevMedian = prevMedianRef.current
    prevMedianRef.current = median
    pendingRef.current += shortestAngleDelta(prevMedian, median)
    // Epsilon guards against float accumulation stalling exactly at the band.
    if (Math.abs(pendingRef.current) >= HEADING_DEADBAND - 1e-9) {
      const applied = pendingRef.current
      pendingRef.current = 0
      setDisplay((d) => (d ?? 0) + applied)
    }
  }, [raw])

  return { heading: display, reliable }
}

/**
 * Filter: accumulate per-update deltas and only move when the accumulated
 * change exceeds the deadband. Slow genuine rotations still pass (they add up);
 * zero-mean jitter never does. Returns null for invalid input (freeze).
 * `wrap` enables shortest-path angular unwrapping (compass headings).
 */
function useFilteredAngle(raw: number | null, deadband: number, wrap: boolean): number | null {
  const [display, setDisplay] = useState<number | null>(null)
  const prevRawRef = useRef<number | null>(null)
  const pendingRef = useRef(0)

  useEffect(() => {
    if (raw == null || !Number.isFinite(raw)) return // freeze at last valid value
    const prevRaw = prevRawRef.current
    prevRawRef.current = raw
    if (prevRaw == null) {
      setDisplay(raw)
      return
    }
    const delta = wrap ? shortestAngleDelta(prevRaw, raw) : raw - prevRaw
    pendingRef.current += delta
    // Epsilon guards against float accumulation stalling exactly at the band.
    if (Math.abs(pendingRef.current) >= deadband - 1e-9) {
      const applied = pendingRef.current
      pendingRef.current = 0
      setDisplay((d) => (d ?? 0) + applied)
    }
  }, [raw, deadband, wrap])

  return display
}

export function OceanMap({
  headingDeg,
  rollDeg,
  pitchDeg,
  online,
  telemetryFresh,
  deviceLabel,
  testMode,
  hazards,
}: {
  headingDeg: number | null
  rollDeg: number | null
  pitchDeg: number | null
  online: boolean
  telemetryFresh: boolean
  deviceLabel: string
  testMode: boolean
  hazards: string[]
}) {
  const reducedMotion = usePrefersReducedMotion()
  // Median+deadband-filtered heading — the ONLY driver of ship rotation.
  // When telemetry is stale (no fresh data for >10s), the raw input is
  // nulled, which causes useStableHeading to freeze at the last valid value.
  const { heading: displayHeading, reliable: headingReliable } = useStableHeading(
    telemetryFresh ? headingDeg : null,
  )
  const displayRoll =
    useFilteredAngle(telemetryFresh ? rollDeg : null, ATTITUDE_DEADBAND, false) ?? 0
  const displayPitch =
    useFilteredAngle(telemetryFresh ? pitchDeg : null, ATTITUDE_DEADBAND, false) ?? 0

  const vesselColor = online ? '#1fe1c4' : '#475569'
  const rollLean = Math.max(-MAX_ROLL_LEAN, Math.min(MAX_ROLL_LEAN, displayRoll))
  // Pitch foreshortens the hull very slightly (fore/aft tilt seen from above).
  const pitchSquash = 1 - (Math.min(Math.abs(displayPitch), 15) / 15) * 0.06
  const transition = reducedMotion ? 'none' : 'transform 1s cubic-bezier(0.4, 0, 0.2, 1)'

  return (
    <div className="relative overflow-hidden rounded-xl border border-abyss-600/40 bg-abyss-950/80">
      {/* Hazard chips — only real fusion/comm-derived hazards are passed in */}
      {hazards.length > 0 && (
        <div className="absolute right-3 top-3 z-10 flex flex-col items-end gap-1.5">
          {hazards.map((h) => (
            <span
              key={h}
              className="rounded-md border border-warning-600/40 bg-warning-500/10 px-2 py-1 text-[9px] font-bold uppercase tracking-widest text-warning-400 backdrop-blur-sm"
            >
              ⚠ {h}
            </span>
          ))}
        </div>
      )}
      {testMode && (
        <span className="absolute left-3 top-3 z-10 rounded-md border border-critical-600/50 bg-critical-500/10 px-2 py-1 text-[9px] font-bold uppercase tracking-widest text-critical-400 backdrop-blur-sm">
          Test Mode — simulated link failure
        </span>
      )}

      <svg
        viewBox={`0 0 640 400`}
        className="h-[400px] w-full"
        role="img"
        aria-label={`Operational view. ${deviceLabel} heading ${
          displayHeading !== null && headingReliable
            ? `${Math.round(((displayHeading % 360) + 360) % 360)} degrees`
            : displayHeading !== null
              ? 'unreliable, signal quality poor'
              : 'unavailable'
        }.`}
      >
        <defs>
          <filter id="watch-vessel-glow" x="-100%" y="-100%" width="300%" height="300%">
            <feGaussianBlur stdDeviation="4" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Chart grid */}
        {Array.from({ length: 9 }, (_, i) => (
          <line
            key={`v${i}`}
            x1={(i + 1) * 64}
            y1={0}
            x2={(i + 1) * 64}
            y2={400}
            stroke="#0f2035"
            strokeWidth="0.5"
            opacity="0.5"
          />
        ))}
        {Array.from({ length: 5 }, (_, i) => (
          <line
            key={`h${i}`}
            x1={0}
            y1={(i + 1) * 66.6}
            x2={640}
            y2={(i + 1) * 66.6}
            stroke="#0f2035"
            strokeWidth="0.5"
            opacity="0.5"
          />
        ))}

        {/* Compass rose */}
        <circle cx={CX} cy={CY} r={150} fill="none" stroke="#172c4d" strokeWidth="1" />
        <circle
          cx={CX}
          cy={CY}
          r={110}
          fill="none"
          stroke="#172c4d"
          strokeWidth="0.5"
          strokeDasharray="2 4"
        />
        {TICKS.map((t, i) => (
          <line
            key={i}
            {...t}
            stroke={t.major ? '#3d5577' : '#22364f'}
            strokeWidth={t.major ? 1.2 : 0.75}
          />
        ))}
        <text
          x={CX}
          y={CY - 128}
          textAnchor="middle"
          fontSize="11"
          fontWeight="700"
          fontFamily="monospace"
          fill="#3d5577"
        >
          N
        </text>
        <text
          x={CX + 130}
          y={CY + 4}
          textAnchor="middle"
          fontSize="11"
          fontWeight="700"
          fontFamily="monospace"
          fill="#3d5577"
        >
          E
        </text>
        <text
          x={CX}
          y={CY + 138}
          textAnchor="middle"
          fontSize="11"
          fontWeight="700"
          fontFamily="monospace"
          fill="#3d5577"
        >
          S
        </text>
        <text
          x={CX - 130}
          y={CY + 4}
          textAnchor="middle"
          fontSize="11"
          fontWeight="700"
          fontFamily="monospace"
          fill="#3d5577"
        >
          W
        </text>

        {/* Vessel — rotated ONLY by the filtered live QMC5883L heading */}
        <g transform={`translate(${CX} ${CY})`}>
          <g style={{ transform: `rotate(${displayHeading ?? 0}deg)`, transition }}>
            {/* Attitude: real MPU6050 roll (lateral lean) + pitch (slight squash) */}
            <g
              style={{
                transform: `skewX(${-rollLean}deg) scaleY(${pitchSquash})`,
                transition,
              }}
            >
              {/* Heading vector ahead of the bow */}
              <line
                x1={0}
                y1={-30}
                x2={0}
                y2={-58}
                stroke={vesselColor}
                strokeWidth="1"
                strokeDasharray="3 3"
                opacity="0.6"
              />
              <path
                d="M 0 -30 C 7 -20 9 -8 9 8 L 9 20 C 9 24 4 26 0 26 C -4 26 -9 24 -9 20 L -9 8 C -9 -8 -7 -20 0 -30 Z"
                fill={online ? 'rgba(31,225,196,0.14)' : 'rgba(71,85,105,0.14)'}
                stroke={vesselColor}
                strokeWidth="1.5"
                filter={online ? 'url(#watch-vessel-glow)' : undefined}
              />
              {/* Centerline + bridge */}
              <line
                x1={0}
                y1={-24}
                x2={0}
                y2={20}
                stroke={vesselColor}
                strokeWidth="0.75"
                opacity="0.5"
              />
              <rect x={-5} y={2} width={10} height={8} rx={1} fill={vesselColor} opacity="0.65" />
            </g>
            {/* Heading dot on the compass ring */}
            {displayHeading !== null && (
              <circle cx={0} cy={-150} r={3} fill={vesselColor} filter="url(#watch-vessel-glow)" />
            )}
          </g>
        </g>

        {/* Offline veil */}
        {!online && (
          <>
            <rect x={0} y={0} width={640} height={400} fill="#030a13" opacity="0.55" />
            <text
              x={CX}
              y={CY + 70}
              textAnchor="middle"
              fontSize="11"
              fontWeight="700"
              fontFamily="monospace"
              fill="#ef4444"
            >
              ✕ TELEMETRY OFFLINE
            </text>
          </>
        )}
      </svg>

      {/* Readouts — all values from live telemetry */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-abyss-700/50 px-3 py-2">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[10px]">
          <span className="text-mist-500">
            HDG{' '}
            <span
              className={`font-bold ${displayHeading !== null && online ? 'text-signal-400' : 'text-mist-600'}`}
            >
              {displayHeading !== null
                ? `${Math.round(((displayHeading % 360) + 360) % 360)
                    .toString()
                    .padStart(3, '0')}°`
                : '———'}
            </span>
            <span className="ml-1 text-mist-600">QMC5883L</span>
            {!headingReliable && (
              <span className="ml-1.5 rounded border border-warning-600/40 bg-warning-500/10 px-1 py-px text-[8px] font-bold uppercase tracking-widest text-warning-400">
                unreliable
              </span>
            )}
          </span>
          <span className="text-mist-500">
            ROL{' '}
            <span
              className={`font-bold ${rollDeg !== null && online ? 'text-signal-400' : 'text-mist-600'}`}
            >
              {rollDeg !== null
                ? `${displayRoll >= 0 ? '+' : ''}${displayRoll.toFixed(1)}°`
                : '———'}
            </span>
            <span className="ml-1 text-mist-600">MPU6050</span>
          </span>
          <span className="text-mist-500">
            PIT{' '}
            <span
              className={`font-bold ${pitchDeg !== null && online ? 'text-signal-400' : 'text-mist-600'}`}
            >
              {pitchDeg !== null
                ? `${displayPitch >= 0 ? '+' : ''}${displayPitch.toFixed(1)}°`
                : '———'}
            </span>
            <span className="ml-1 text-mist-600">MPU6050</span>
          </span>
          <span className="text-mist-600">POS: awaiting position data</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span
            className={`h-1.5 w-1.5 rounded-full ${online ? 'bg-signal-500' : 'bg-critical-500'}`}
          />
          <span
            className={`font-mono text-[10px] font-semibold ${online ? 'text-signal-400' : 'text-critical-400'}`}
          >
            {deviceLabel.toUpperCase()}
          </span>
        </div>
      </div>
    </div>
  )
}
