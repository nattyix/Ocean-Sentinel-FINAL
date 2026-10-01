import { useRef, useEffect, useState } from 'react'
import type { Vector3 } from '@/types/hardware'

/**
 * Tilt angle derivation — shared with attitude.ts.
 * Maps accelerometer axis + gravity to a tilt angle in degrees.
 */
function tiltAngle(accel: number, other: number): number {
  return (Math.atan2(accel, Math.abs(other) + 9.80665) * 180) / Math.PI
}

/**
 * Exponential smoothing (lerp toward target).
 * Only runs when accelerometer data arrives (poll-driven), NOT on a timer.
 */
function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t
}

/* ── SVG vessel scene ── */
interface VesselSceneProps {
  roll: number
  pitch: number
}

function VesselScene({ roll, pitch }: VesselSceneProps) {
  const w = 600
  const h = 380
  const waterY = 148
  const shipX = w / 2
  const shipY = waterY

  const clampRoll = Math.max(-30, Math.min(30, roll))
  const clampPitch = Math.max(-18, Math.min(18, pitch))

  /* ── wave config ── */
  const bgWaves = [
    { baseY: waterY - 2, opacity: 0.5, amp: 4.5, freq: 1.8, speed: 9, color: '16,62,105' },
    { baseY: waterY + 1, opacity: 0.4, amp: 3.8, freq: 2.2, speed: 12, color: '12,50,88' },
    { baseY: waterY + 5, opacity: 0.32, amp: 3.2, freq: 2.8, speed: 15, color: '9,40,72' },
    { baseY: waterY + 10, opacity: 0.24, amp: 2.8, freq: 2.0, speed: 18, color: '7,32,58' },
    { baseY: waterY + 18, opacity: 0.16, amp: 2.2, freq: 2.5, speed: 22, color: '5,24,44' },
  ]
  const fgWaves = [
    { baseY: waterY + 3, opacity: 0.25, amp: 3, freq: 2.6, speed: 10, color: '11,46,78' },
    { baseY: waterY + 8, opacity: 0.18, amp: 2.2, freq: 3.2, speed: 14, color: '8,36,62' },
    { baseY: waterY + 16, opacity: 0.12, amp: 1.8, freq: 3.8, speed: 18, color: '6,28,50' },
  ]

  function wavePts(baseY: number, amp: number, freq: number, phase: number) {
    const pw = w * 2.4
    const pts: string[] = []
    for (let x = -w * 0.7; x <= pw - w * 0.7; x += 5) {
      const y =
        baseY +
        Math.sin(((x + phase) / (w / freq)) * Math.PI * 2) * amp +
        Math.sin(((x + phase * 0.65) / (w / (freq * 1.5))) * Math.PI * 2) * (amp * 0.35) +
        Math.cos(((x + phase * 1.1) / (w / (freq * 0.8))) * Math.PI * 2) * (amp * 0.15)
      pts.push(`${x},${y.toFixed(1)}`)
    }
    pts.push(`${pw - w * 0.7},${h + 10}`, `${-w * 0.7},${h + 10}`)
    return pts.join(' ')
  }

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-full" preserveAspectRatio="xMidYMid meet">
      <defs>
        <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#040c16" />
          <stop offset="60%" stopColor="#071320" />
          <stop offset="100%" stopColor="#0b1e32" />
        </linearGradient>
        <linearGradient id="waterDeep" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#0c2640" />
          <stop offset="50%" stopColor="#071a30" />
          <stop offset="100%" stopColor="#030d1a" />
        </linearGradient>
        <linearGradient id="hullAbove" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#f1f5f9" />
          <stop offset="50%" stopColor="#e2e8f0" />
          <stop offset="100%" stopColor="#cbd5e1" />
        </linearGradient>
        <linearGradient id="hullBelow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1e293b" />
          <stop offset="100%" stopColor="#0f172a" />
        </linearGradient>
        <linearGradient id="bridgeGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#4a5e73" />
          <stop offset="100%" stopColor="#334155" />
        </linearGradient>
        <linearGradient id="upperDeck" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#f8fafc" />
          <stop offset="100%" stopColor="#e2e8f0" />
        </linearGradient>
        <linearGradient id="windowGlow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1a6b8a" />
          <stop offset="100%" stopColor="#0e4a60" />
        </linearGradient>
        <linearGradient id="bridgeWindow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1e8aad" />
          <stop offset="100%" stopColor="#0f5e78" />
        </linearGradient>
        <linearGradient id="flagGrad" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#f59e0b" />
          <stop offset="100%" stopColor="#d97706" />
        </linearGradient>
        <linearGradient id="hullReflect" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#94a3b8" stopOpacity="0.18" />
          <stop offset="100%" stopColor="#475569" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="waveHighlight" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="rgba(120,180,220,0.12)" />
          <stop offset="100%" stopColor="rgba(120,180,220,0)" />
        </linearGradient>
        <filter id="shipShadow">
          <feDropShadow dx="0" dy="6" stdDeviation="10" floodColor="#000" floodOpacity="0.4" />
        </filter>
        <filter id="windowBlur">
          <feGaussianBlur stdDeviation="1.5" />
        </filter>
        <filter id="softGlow">
          <feGaussianBlur stdDeviation="3" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <clipPath id="sceneClip">
          <rect x="0" y="0" width={w} height={h} />
        </clipPath>
      </defs>

      <g clipPath="url(#sceneClip)">
        {/* ── Sky ── */}
        <rect x="0" y="0" width={w} height={waterY + 20} fill="url(#skyGrad)" />

        {/* subtle horizon haze */}
        <rect x="0" y={waterY - 15} width={w} height="20" fill="rgba(12,38,62,0.4)" />

        {/* stars */}
        {[
          [55, 22],
          [120, 12],
          [195, 35],
          [280, 8],
          [350, 28],
          [430, 15],
          [510, 38],
          [560, 10],
          [85, 48],
          [240, 5],
          [400, 45],
          [160, 55],
          [340, 18],
          [480, 32],
          [105, 8],
          [460, 50],
          [295, 42],
        ].map(([sx, sy], i) => (
          <circle
            key={`s-${i}`}
            cx={sx}
            cy={sy}
            r={i % 4 === 0 ? 1.3 : i % 3 === 0 ? 1 : 0.7}
            fill="white"
            opacity={0.2 + (i % 5) * 0.1}
          />
        ))}

        {/* faint distant glow on horizon */}
        <ellipse cx={w * 0.35} cy={waterY - 5} rx="120" ry="18" fill="rgba(14,165,233,0.04)" />
        <ellipse cx={w * 0.7} cy={waterY - 3} rx="80" ry="12" fill="rgba(14,165,233,0.03)" />

        {/* ── Water body ── */}
        <rect x="0" y={waterY} width={w} height={h - waterY} fill="url(#waterDeep)" />

        {/* ── Background waves ── */}
        {bgWaves.map((wl, i) => (
          <polygon
            key={`bgw-${i}`}
            points={wavePts(wl.baseY, wl.amp, wl.freq, i * 42)}
            fill={`rgba(${wl.color},${wl.opacity})`}
            className="animate-wave"
            style={{ animationDuration: `${wl.speed}s`, animationDelay: `${i * -2.2}s` }}
          />
        ))}

        {/* wave highlights — thin bright crests */}
        {[waterY - 1, waterY + 3, waterY + 8].map((wy, i) => {
          const pts: string[] = []
          const pw = w * 2.4
          for (let x = -w * 0.7; x <= pw - w * 0.7; x += 10) {
            const y =
              wy + Math.sin(((x + i * 50) / (w / (2 + i * 0.5))) * Math.PI * 2) * (3 - i * 0.5)
            pts.push(`${x},${y.toFixed(1)}`)
          }
          return (
            <polyline
              key={`wh-${i}`}
              points={pts.join(' ')}
              fill="none"
              stroke={`rgba(140,200,240,${0.08 - i * 0.02})`}
              strokeWidth="1.2"
              className="animate-wave"
              style={{ animationDuration: `${10 + i * 3}s`, animationDelay: `${i * -1.5}s` }}
            />
          )
        })}

        {/* ── SHIP GROUP ── */}
        <g
          filter="url(#shipShadow)"
          transform={`translate(${shipX}, ${shipY + clampPitch * 0.5}) rotate(${clampRoll})`}
        >
          {/* hull reflection in water */}
          <g transform="scale(1,-1) translate(0,-56)" opacity="0.12">
            <path d="M-100,10 L-90,28 Q0,38 90,28 L100,10 Z" fill="#94a3b8" />
            <path d="M-108,-2 L-100,10 L100,10 L108,-2 L100,-8 Q0,-10 -100,-8 Z" fill="#94a3b8" />
          </g>

          {/* shadow on water */}
          <ellipse cx="0" cy="32" rx="115" ry="12" fill="rgba(0,0,0,0.22)" />

          {/* Hull — below waterline */}
          <path
            d="M-100,10 L-90,28 Q0,38 90,28 L100,10 Z"
            fill="url(#hullBelow)"
            stroke="#283548"
            strokeWidth="0.5"
          />

          {/* Hull — above waterline */}
          <path
            d="M-108,-2 L-100,10 L100,10 L108,-2 L100,-8 Q0,-10 -100,-8 Z"
            fill="url(#hullAbove)"
            stroke="#94a3b8"
            strokeWidth="0.8"
          />

          {/* hull highlight streak */}
          <path
            d="M-104,-5 Q0,-8 104,-5"
            fill="none"
            stroke="rgba(255,255,255,0.15)"
            strokeWidth="0.8"
          />

          {/* waterline accent */}
          <path
            d="M-106,-1 L-98,10 Q0,18 98,10 L106,-1"
            fill="none"
            stroke="#0ea5e9"
            strokeWidth="1.2"
            opacity="0.35"
          />

          {/* Bow */}
          <path
            d="M-108,-2 L-128,-9 L-120,-2 L-108,4 Z"
            fill="#e8edf2"
            stroke="#94a3b8"
            strokeWidth="0.8"
          />

          {/* Stern */}
          <path
            d="M108,-2 L120,-5 Q125,0 120,7 L108,4 Z"
            fill="#cbd5e1"
            stroke="#94a3b8"
            strokeWidth="0.8"
          />

          {/* Main deck */}
          <rect
            x="-100"
            y="-10"
            width="200"
            height="8"
            rx="1"
            fill="#1a2636"
            stroke="#283548"
            strokeWidth="0.5"
          />

          {/* deck surface texture lines */}
          {[-80, -60, -40, -20, 0, 20, 40, 60, 80].map((dx) => (
            <line
              key={`dt-${dx}`}
              x1={dx}
              y1={-9.5}
              x2={dx}
              y2={-2.5}
              stroke="#22303e"
              strokeWidth="0.3"
            />
          ))}

          {/* Railing posts */}
          {[-90, -72, -54, -36, -18, 0, 18, 36, 54, 72, 90].map((rx) => (
            <line
              key={`rp-${rx}`}
              x1={rx}
              y1={-10}
              x2={rx}
              y2={-17}
              stroke="#5a6e82"
              strokeWidth="0.5"
            />
          ))}
          <line x1={-92} y1={-17} x2={92} y2={-17} stroke="#5a6e82" strokeWidth="0.7" />

          {/* ── Lower superstructure ── */}
          <rect
            x="-68"
            y="-27"
            width="136"
            height="17"
            rx="2"
            fill="url(#upperDeck)"
            stroke="#b0bec5"
            strokeWidth="0.5"
          />

          {/* lower windows */}
          {[-58, -44, -30, -16, -2, 12, 26, 40, 54].map((wx) => (
            <g key={`lw-${wx}`}>
              <rect
                x={wx}
                y={-24}
                width="9"
                height="5.5"
                rx="1"
                fill="url(#windowGlow)"
                opacity="0.9"
              />
              <rect x={wx} y={-24} width="9" height="2" rx="1" fill="rgba(180,220,240,0.12)" />
            </g>
          ))}

          {/* ── Upper bridge ── */}
          <rect
            x="-42"
            y="-46"
            width="84"
            height="19"
            rx="2"
            fill="url(#bridgeGrad)"
            stroke="#5a6e82"
            strokeWidth="0.5"
          />

          {/* bridge windows — larger, brighter */}
          {[-34, -20, -6, 8, 22].map((wx) => (
            <g key={`bw-${wx}`}>
              <rect
                x={wx}
                y={-43}
                width="11"
                height="8"
                rx="1"
                fill="url(#bridgeWindow)"
                opacity="0.95"
              />
              {/* glass highlight */}
              <rect
                x={wx + 1}
                y={-42.5}
                width="4"
                height="2.5"
                rx="0.5"
                fill="rgba(180,230,255,0.15)"
              />
            </g>
          ))}

          {/* bridge window glow (blurred behind) */}
          <rect
            x="-36"
            y={-42}
            width="72"
            height="6"
            rx="2"
            fill="rgba(30,138,173,0.08)"
            filter="url(#windowBlur)"
          />

          {/* upper railing */}
          {[-38, -22, -6, 10, 26, 38].map((rx) => (
            <line
              key={`ur-${rx}`}
              x1={rx}
              y1={-46}
              x2={rx}
              y2={-50}
              stroke="#8a9aaa"
              strokeWidth="0.4"
            />
          ))}
          <line x1={-39} y1={-50} x2={39} y2={-50} stroke="#8a9aaa" strokeWidth="0.6" />

          {/* ── Mast ── */}
          <line x1="0" y1={-50} x2="0" y2={-82} stroke="#8a9aaa" strokeWidth="1.8" />
          <ellipse cx="0" cy={-50} rx="5" ry="2" fill="#5a6e82" />

          {/* radar dome */}
          <ellipse
            cx="0"
            cy={-82}
            rx="7"
            ry="4.5"
            fill="#e8edf2"
            stroke="#94a3b8"
            strokeWidth="0.5"
          />
          <ellipse cx="-1" cy={-83.5} rx="3" ry="1.5" fill="rgba(255,255,255,0.1)" />

          {/* antenna */}
          <line x1="0" y1={-86.5} x2="0" y2={-96} stroke="#8a9aaa" strokeWidth="1" />
          <circle cx="0" cy={-97} r="1.8" fill="#fbbf24" opacity="0.9" />
          <circle cx="0" cy={-97} r="4" fill="#fbbf24" opacity="0.1" filter="url(#softGlow)" />

          {/* flag */}
          <path d="M0,-97 L17,-92 L0,-87 Z" fill="url(#flagGrad)" />

          {/* antenna arrays */}
          <line x1="-32" y1={-27} x2="-38" y2={-40} stroke="#5a6e82" strokeWidth="0.7" />
          <circle
            cx="-38"
            cy={-41}
            r="1.8"
            fill="none"
            stroke="#5eead4"
            strokeWidth="0.5"
            opacity="0.5"
          />
          <line x1="32" y1={-27} x2="38" y2={-40} stroke="#5a6e82" strokeWidth="0.7" />
          <circle
            cx="38"
            cy={-41}
            r="1.8"
            fill="none"
            stroke="#5eead4"
            strokeWidth="0.5"
            opacity="0.5"
          />

          {/* ── Navigation lights ── */}
          {/* bow — green */}
          <circle cx={-124} cy={-5} r="3.5" fill="#22c55e" opacity="0.9" />
          <circle cx={-124} cy={-5} r="8" fill="#22c55e" opacity="0.08" filter="url(#softGlow)" />

          {/* stern — red */}
          <circle cx={122} cy={1} r="3" fill="#ef4444" opacity="0.9" />
          <circle cx={122} cy={1} r="7" fill="#ef4444" opacity="0.07" filter="url(#softGlow)" />

          {/* masthead — white */}
          <circle cx="0" cy={-98} r="2" fill="white" opacity="0.7" />
          <circle cx="0" cy={-98} r="5" fill="white" opacity="0.06" filter="url(#softGlow)" />

          {/* deck lights */}
          {[-65, -35, -5, 25, 55].map((lx) => (
            <g key={`dl-${lx}`}>
              <circle cx={lx} cy={-9} r="1.2" fill="#fbbf24" opacity="0.55" />
              <circle cx={lx} cy={-9} r="3" fill="#fbbf24" opacity="0.06" />
            </g>
          ))}

          {/* labels */}
          <text
            x={-88}
            y={-54}
            fontSize="6.5"
            fill="#4a5e73"
            textAnchor="middle"
            fontFamily="Inter,sans-serif"
            fontWeight="500"
            letterSpacing="0.5"
          >
            FWD
          </text>
          <text
            x={88}
            y={-54}
            fontSize="6.5"
            fill="#4a5e73"
            textAnchor="middle"
            fontFamily="Inter,sans-serif"
            fontWeight="500"
            letterSpacing="0.5"
          >
            AFT
          </text>
        </g>

        {/* ── Wake lines behind vessel ── */}
        {[0, 1, 2].map((i) => {
          const wakeY = shipY + 14 + i * 8
          const spread = 50 + i * 25
          const opacity = 0.12 - i * 0.03
          return (
            <path
              key={`wake-${i}`}
              d={`M${shipX - spread},${wakeY} Q${shipX},${wakeY - 3 + i * 2} ${shipX + spread},${wakeY}`}
              fill="none"
              stroke={`rgba(140,200,240,${opacity})`}
              strokeWidth={1.2 - i * 0.3}
              className="animate-wave"
              style={{ animationDuration: `${6 + i * 2}s` }}
            />
          )
        })}

        {/* ── Bow wave / displacement ── */}
        <path
          d={`M${shipX - 130},${shipY + 2} Q${shipX - 140},${shipY - 8} ${shipX - 155},${shipY - 4}`}
          fill="none"
          stroke="rgba(180,220,250,0.1)"
          strokeWidth="1.5"
        />
        <path
          d={`M${shipX - 130},${shipY + 4} Q${shipX - 145},${shipY - 2} ${shipX - 165},${shipY + 2}`}
          fill="none"
          stroke="rgba(180,220,250,0.07)"
          strokeWidth="1"
        />

        {/* ── Foreground waves ── */}
        {fgWaves.map((fw, i) => (
          <polygon
            key={`fgw-${i}`}
            points={wavePts(fw.baseY, fw.amp, fw.freq, i * 65 + 15)}
            fill={`rgba(${fw.color},${fw.opacity})`}
            className="animate-wave-reverse"
            style={{ animationDuration: `${fw.speed}s`, animationDelay: `${i * -2.8}s` }}
          />
        ))}

        {/* ── Foam / spray ── */}
        {[...Array(14)].map((_, i) => (
          <circle
            key={`foam-${i}`}
            cx={30 + i * 40}
            cy={waterY + 1 + Math.sin(i * 1.7) * 5}
            r={0.6 + (i % 3) * 0.35}
            fill="rgba(160,200,230,0.2)"
            className="animate-foam"
            style={{ animationDuration: `${2.5 + i * 0.4}s`, animationDelay: `${i * 0.35}s` }}
          />
        ))}

        {/* horizon glow line */}
        <line
          x1="0"
          y1={waterY}
          x2={w}
          y2={waterY}
          stroke="rgba(14,165,233,0.06)"
          strokeWidth="1.5"
        />
      </g>
    </svg>
  )
}

/* ── Main exported component ── */
export interface MPU6050VesselProps {
  accelerometer: Vector3 | null
  gyroscope: Vector3 | null
}

export function MPU6050Vessel({ accelerometer, gyroscope }: MPU6050VesselProps) {
  const smoothRollRef = useRef(0)
  const smoothPitchRef = useRef(0)
  const [smoothRoll, setSmoothRoll] = useState(0)
  const [smoothPitch, setSmoothPitch] = useState(0)

  const online = accelerometer !== null && gyroscope !== null

  useEffect(() => {
    if (!accelerometer) return

    const targetRoll = tiltAngle(accelerometer.y, accelerometer.z)
    const targetPitch = tiltAngle(accelerometer.x, accelerometer.z)

    smoothRollRef.current = lerp(smoothRollRef.current, targetRoll, 0.15)
    smoothPitchRef.current = lerp(smoothPitchRef.current, targetPitch, 0.15)

    setSmoothRoll(smoothRollRef.current)
    setSmoothPitch(smoothPitchRef.current)
  }, [accelerometer])

  if (!online) {
    return (
      <div className="flex flex-col items-center justify-center" style={{ minHeight: 320 }}>
        <div className="h-[300px] w-full rounded-lg border border-dashed border-abyss-600/60 bg-abyss-900/30 flex flex-col items-center justify-center gap-3">
          <div className="h-2 w-2 rounded-full bg-mist-600" />
          <p className="text-sm text-mist-500">MPU6050 — Physical Sensor Offline</p>
          <p className="text-[10px] text-mist-600">Waiting for MPU6050 telemetry from ESP32.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-2">
      <div
        className="relative w-full overflow-hidden rounded-lg border border-abyss-700/40"
        style={{ minHeight: 320 }}
      >
        <VesselScene roll={smoothRoll} pitch={smoothPitch} />

        {/* overlay: roll/pitch */}
        <div className="absolute bottom-3 left-3 flex gap-5 rounded-md bg-abyss-950/75 px-3.5 py-2 backdrop-blur-sm border border-abyss-700/30">
          <div className="text-center">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Roll</p>
            <p className="font-mono text-xs font-medium text-white">{smoothRoll.toFixed(1)}°</p>
          </div>
          <div className="text-center">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Pitch</p>
            <p className="font-mono text-xs font-medium text-white">{smoothPitch.toFixed(1)}°</p>
          </div>
        </div>

        {/* overlay: sensor status — premium */}
        <div className="absolute top-3 right-3 flex items-center gap-2 rounded-md bg-abyss-950/75 px-3 py-1.5 backdrop-blur-sm border border-abyss-700/30">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-signal-400 opacity-40" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-signal-400" />
          </span>
          <div className="flex flex-col">
            <span className="text-[9px] font-semibold uppercase tracking-wider text-signal-400 leading-none">
              Physical Sensor Live
            </span>
            <span className="text-[8px] text-mist-600 leading-none mt-0.5">
              Connected · Real-time
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
