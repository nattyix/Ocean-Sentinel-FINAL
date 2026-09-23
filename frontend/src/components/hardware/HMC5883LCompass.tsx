import { useRef, useEffect, useState } from 'react'
import type { Vector3 } from '@/types/hardware'

function headingFromField(x: number, y: number): number {
  const deg = (Math.atan2(y, x) * 180) / Math.PI
  return (deg + 360) % 360
}

function formatAngle(deg: number): string {
  return `${Math.round(deg)}°`
}

function formatField(val: number): string {
  return val.toFixed(1)
}

/* shortest-path angular difference */
function angleDelta(a: number, b: number): number {
  let d = b - a
  if (d > 180) d -= 360
  if (d < -180) d += 360
  return d
}

/* smooth heading via rAF — handles 0/360 crossing */
function useSmoothHeading(target: number): number {
  const [display, setDisplay] = useState(target)
  const currentRef = useRef(target)
  const rafRef = useRef(0)

  useEffect(() => {
    let active = true
    const loop = () => {
      if (!active) return
      const delta = angleDelta(currentRef.current, target)
      if (Math.abs(delta) < 0.15) {
        currentRef.current = target
      } else {
        currentRef.current = (currentRef.current + delta * 0.12 + 360) % 360
      }
      setDisplay(currentRef.current)
      rafRef.current = requestAnimationFrame(loop)
    }
    rafRef.current = requestAnimationFrame(loop)
    return () => {
      active = false
      cancelAnimationFrame(rafRef.current)
    }
  }, [target])

  return display
}

/* ── Premium compass SVG ── */
interface CompassSvgProps {
  heading: number
}

function CompassSvg({ heading }: CompassSvgProps) {
  const size = 260
  const cx = size / 2
  const cy = size / 2
  const outerR = size / 2 - 14
  const innerR = outerR - 10
  const tickR = outerR - 2
  const needleLen = innerR * 0.68

  const cardinals = [
    { label: 'N', angle: 0, color: '#f87171' },
    { label: 'E', angle: 90, color: '#94a3b8' },
    { label: 'S', angle: 180, color: '#94a3b8' },
    { label: 'W', angle: 270, color: '#94a3b8' },
  ]

  /* tick marks: 72 ticks = every 5° */
  const ticks: { x1: number; y1: number; x2: number; y2: number; major: boolean; mid: boolean }[] = []
  for (let i = 0; i < 72; i++) {
    const deg = i * 5
    const a = (deg * Math.PI) / 180
    const major = deg % 30 === 0
    const mid = deg % 10 === 0 && !major
    const len = major ? 10 : mid ? 7 : 4
    ticks.push({
      x1: cx + (tickR - len) * Math.sin(a),
      y1: cy - (tickR - len) * Math.cos(a),
      x2: cx + tickR * Math.sin(a),
      y2: cy - tickR * Math.cos(a),
      major,
      mid,
    })
  }

  /* degree labels every 30° (excluding cardinals) */
  const degLabels = [30, 60, 120, 150, 210, 240, 300, 330]

  /* needle */
  const needleRad = (heading * Math.PI) / 180
  const nx = cx + needleLen * Math.sin(needleRad)
  const ny = cy - needleLen * Math.cos(needleRad)
  const tx = cx - needleLen * 0.22 * Math.sin(needleRad)
  const ty = cy + needleLen * 0.22 * Math.cos(needleRad)

  return (
    <svg viewBox={`0 0 ${size} ${size}`} className="w-full max-w-[260px] mx-auto compass-svg">
      <defs>
        <radialGradient id="compassBg" cx="50%" cy="45%" r="50%">
          <stop offset="0%" stopColor="#111c2e" />
          <stop offset="100%" stopColor="#080f1a" />
        </radialGradient>
        <radialGradient id="needleGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#ef4444" stopOpacity="0.3" />
          <stop offset="100%" stopColor="#ef4444" stopOpacity="0" />
        </radialGradient>
        <filter id="needleBlur">
          <feGaussianBlur stdDeviation="2" />
        </filter>
      </defs>

      {/* outer ring */}
      <circle cx={cx} cy={cy} r={outerR + 3} fill="none" stroke="#1e293b" strokeWidth="1" />
      <circle cx={cx} cy={cy} r={outerR} fill="url(#compassBg)" stroke="#334155" strokeWidth="1.5" />

      {/* inner ring */}
      <circle cx={cx} cy={cy} r={innerR} fill="none" stroke="#1e293b" strokeWidth="0.6" />

      {/* inner fill */}
      <circle cx={cx} cy={cy} r={innerR - 1} fill="#0a1524" opacity="0.5" />

      {/* tick marks */}
      {ticks.map((t, i) => (
        <line key={`t-${i}`}
          x1={t.x1} y1={t.y1} x2={t.x2} y2={t.y2}
          stroke={t.major ? '#94a3b8' : t.mid ? '#4a5e73' : '#2a3a4e'}
          strokeWidth={t.major ? 1.8 : t.mid ? 1 : 0.5}
          strokeLinecap="round" />
      ))}

      {/* degree labels (non-cardinal) */}
      {degLabels.map((deg) => {
        const a = ((deg * Math.PI) / 180)
        const lr = innerR - 16
        return (
          <text key={`dl-${deg}`}
            x={cx + lr * Math.sin(a)} y={cy - lr * Math.cos(a)}
            textAnchor="middle" dominantBaseline="central"
            fontSize="8" fill="#4a5e73" fontFamily="Inter,sans-serif"
            fontWeight="500">
            {deg}
          </text>
        )
      })}

      {/* cardinal labels */}
      {cardinals.map((c) => {
        const a = (c.angle * Math.PI) / 180
        const lr = innerR - 16
        return (
          <text key={c.label}
            x={cx + lr * Math.sin(a)} y={cy - lr * Math.cos(a)}
            textAnchor="middle" dominantBaseline="central"
            fontSize="13" fill={c.color} fontFamily="Inter,sans-serif"
            fontWeight="700" letterSpacing="0.5">
            {c.label}
          </text>
        )
      })}

      {/* needle glow (blurred red circle behind needle tip) */}
      <circle cx={nx} cy={ny} r="10" fill="url(#needleGlow)" filter="url(#needleBlur)" />

      {/* needle — north (red) */}
      <polygon
        points={`${nx},${ny} ${cx + 3.5},${cy + 2.5} ${cx - 3.5},${cy + 2.5}`}
        fill="#ef4444" />

      {/* needle — south (gray counterweight) */}
      <polygon
        points={`${tx},${ty} ${cx + 3.5},${cy - 2.5} ${cx - 3.5},${cy - 2.5}`}
        fill="#64748b" />

      {/* center cap */}
      <circle cx={cx} cy={cy} r="5" fill="#334155" stroke="#4a5e73" strokeWidth="1" />
      <circle cx={cx} cy={cy} r="2.5" fill="#64748b" />
    </svg>
  )
}

/* ── Main exported component ── */
export interface HMC5883LCompassProps {
  magneticField: Vector3 | null
}

export function HMC5883LCompass({ magneticField }: HMC5883LCompassProps) {
  const online = magneticField !== null
  const rawHeading = online ? headingFromField(magneticField.x, magneticField.y) : 0
  const smoothHeading = useSmoothHeading(rawHeading)

  if (!online) {
    return (
      <div className="flex flex-col items-center justify-center" style={{ minHeight: 320 }}>
        <div className="h-[280px] w-full rounded-lg border border-dashed border-abyss-600/60 bg-abyss-900/30 flex flex-col items-center justify-center gap-3">
          <div className="h-2 w-2 rounded-full bg-mist-600" />
          <p className="text-sm text-mist-500">HMC5883L — Physical Sensor Offline</p>
          <p className="text-[10px] text-mist-600">
            Waiting for HMC5883L telemetry from ESP32.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="compass-panel group flex flex-col gap-4 transition-all duration-300">
      {/* compass */}
      <div className="flex flex-col items-center gap-3">
        <div className="compass-hover-wrap transition-transform duration-300">
          <CompassSvg heading={smoothHeading} />
        </div>

        {/* heading */}
        <div className="text-center">
          <p className="text-[10px] uppercase tracking-widest text-mist-600">Heading</p>
          <p className="font-mono text-2xl font-bold text-white">{formatAngle(smoothHeading)}</p>
        </div>
      </div>

      {/* magnetic field cards */}
      <div className="grid grid-cols-3 gap-2">
        {([
          { axis: 'x' as const, label: 'X', color: '#5eead4' },
          { axis: 'y' as const, label: 'Y', color: '#fbbf24' },
          { axis: 'z' as const, label: 'Z', color: '#f87171' },
        ]).map(({ axis, label, color }) => (
          <div key={axis}
            className="mf-card flex flex-col items-center gap-1 rounded-lg border border-abyss-700/60 bg-abyss-900/40 p-2.5 transition-all duration-200 hover:border-abyss-600/80 hover:bg-abyss-800/50">
            <div className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: color }} />
              <p className="text-[10px] uppercase tracking-widest text-mist-600">{label}</p>
            </div>
            <p className="font-mono text-sm font-medium text-mist-200">
              {formatField(magneticField[axis])}
              <span className="ml-0.5 text-[10px] text-mist-600">μT</span>
            </p>
          </div>
        ))}
      </div>

      {/* sensor status */}
      <div className="flex items-center justify-center gap-2">
        <span className="relative flex h-1.5 w-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-signal-400 opacity-40" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-signal-400" />
        </span>
        <span className="text-[9px] font-medium uppercase tracking-wider text-signal-400">
          HMC5883L Live
        </span>
        <span className="text-[8px] text-mist-600">· Real-time</span>
      </div>
    </div>
  )
}
