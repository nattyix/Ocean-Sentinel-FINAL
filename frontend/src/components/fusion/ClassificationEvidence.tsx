import { useState } from 'react'
import {
  classifyBeaufort,
  classifyKp,
  classifyLiveCommunication,
  classifySeaState,
  type ClassificationEvidence,
  type LiveCommunicationInput,
} from '@/lib/classifications'

/* ------------------------------------------------------------------ */
/* Tone helpers                                                        */
/* ------------------------------------------------------------------ */

type Tone = 'signal' | 'warning' | 'critical'

function toneFor(result: string): Tone {
  const l = result.toUpperCase()
  // Critical patterns checked first so e.g. "MODERATE STORM (G2)" is critical.
  if (
    /(STORM|GALE|HURRICANE|PHENOMENAL|CRITICAL|LINK LOST|SEVERE|EXTREME|VERY HIGH|VERY ROUGH)/.test(
      l,
    ) ||
    /FORCE ([7-9]|1[0-2])\b/.test(l)
  ) {
    return 'critical'
  }
  if (/(MODERATE|DEGRADED|ACTIVE|UNSETTLED|ROUGH|HIGH)/.test(l) || /FORCE [4-6]\b/.test(l)) {
    return 'warning'
  }
  return 'signal'
}

const TONE_TEXT: Record<Tone, string> = {
  signal: 'text-signal-400',
  warning: 'text-warning-400',
  critical: 'text-critical-400',
}

/* ------------------------------------------------------------------ */
/* Evidence detail — the INPUT → RULE → RESULT proof                   */
/* ------------------------------------------------------------------ */

export function EvidenceDetail({ evidence }: { evidence: ClassificationEvidence }) {
  const rows: Array<[string, string]> = [
    ['Measured value', evidence.inputValue],
    ['Reference', evidence.reference],
    ['Rule band', evidence.ruleBand],
    ['Evaluation', evidence.evaluation],
    ['Result', evidence.result],
    ['Source', evidence.source],
  ]
  return (
    <div className="mt-2 rounded-lg border border-abyss-600/50 bg-abyss-950/70 p-2.5">
      <p className="mb-1.5 text-[9px] font-bold uppercase tracking-widest text-mist-500">
        Why this classification?
      </p>
      <dl className="flex flex-col gap-1">
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-[92px_1fr] gap-2 text-[10px] leading-relaxed">
            <dt className="uppercase tracking-wide text-mist-600">{k}</dt>
            <dd
              className={`font-mono ${k === 'Result' ? TONE_TEXT[toneFor(evidence.result)] : 'text-mist-300'}`}
            >
              {v}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-1.5 font-mono text-[9px] text-mist-600">
        {evidence.inputValue} → {evidence.reference.split('(')[0]?.trim()} → {evidence.result}
      </p>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Compact classification row with WHY? toggle                         */
/* ------------------------------------------------------------------ */

export function ModuleClassification({
  moduleLabel,
  valueText,
  evidence,
}: {
  moduleLabel: string
  valueText: string
  evidence: ClassificationEvidence
}) {
  const [open, setOpen] = useState(false)
  const tone = toneFor(evidence.result)
  return (
    <div className="mt-2 rounded-lg border border-abyss-600/40 bg-abyss-900/40 p-2">
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
        <div className="flex flex-wrap items-baseline gap-x-1.5 text-[11px]">
          <span className="uppercase tracking-wide text-mist-500">{moduleLabel}</span>
          <span className="font-mono text-mist-300">{valueText}</span>
          <span className="text-mist-600">→</span>
          <span className={`font-bold ${TONE_TEXT[tone]}`}>{evidence.result}</span>
        </div>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="rounded border border-abyss-600 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-mist-400 transition-colors hover:border-signal-500/50 hover:text-signal-400"
        >
          {open ? 'Hide' : 'ⓘ Why?'}
        </button>
      </div>
      {open && <EvidenceDetail evidence={evidence} />}
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Classification Evidence panel                                       */
/* ------------------------------------------------------------------ */

function EvidenceRow({
  icon,
  title,
  value,
  range,
  result,
  badge,
}: {
  icon: string
  title: string
  value: string
  range: string
  result: string
  badge?: string
}) {
  const tone = toneFor(result)
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-abyss-700/50 py-2 last:border-b-0">
      <div className="flex min-w-0 flex-wrap items-baseline gap-x-2 text-[11px]">
        <span aria-hidden>{icon}</span>
        <span className="font-medium text-mist-300">{title}</span>
        <span className="font-mono text-mist-400">{value}</span>
        <span className="text-mist-600">→</span>
        <span className={`font-bold ${TONE_TEXT[tone]}`}>{result}</span>
      </div>
      <div className="flex items-center gap-2">
        <span className="font-mono text-[10px] text-mist-600">{range}</span>
        {badge && (
          <span
            className={`rounded border px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest ${
              badge === 'LIVE SENSOR DATA'
                ? 'border-signal-600/30 bg-signal-500/10 text-signal-400'
                : 'border-warning-600/30 bg-warning-500/10 text-warning-400'
            }`}
          >
            {badge}
          </span>
        )}
      </div>
    </div>
  )
}

/**
 * Examiner-facing summary: every module's current value, the documented rule
 * band it was evaluated against, and the resulting classification. Wave, wind
 * and geomagnetic rows reflect the DEMO INPUT fields; the communication row
 * always reflects LIVE ESP32 packet counters — never manual values.
 */
export function ClassificationEvidencePanel({
  waveHeightM,
  windMps,
  kpIndex,
  liveStats,
}: {
  waveHeightM: number | null
  windMps: number | null
  kpIndex: number | null
  liveStats: LiveCommunicationInput | null
}) {
  const wave = waveHeightM !== null ? classifySeaState(waveHeightM) : null
  const wind = windMps !== null ? classifyBeaufort(windMps) : null
  const geo = kpIndex !== null ? classifyKp(kpIndex) : null
  const comm = liveStats ? classifyLiveCommunication(liveStats) : null

  return (
    <div className="rounded-xl border border-abyss-600/40 bg-abyss-950/80 p-3">
      <div className="mb-1 flex items-center justify-between">
        <span className="text-[10px] font-semibold uppercase tracking-widest text-mist-400">
          Classification Evidence
        </span>
        <span className="rounded border border-warning-600/30 bg-warning-500/10 px-1.5 py-0.5 text-[8px] font-bold uppercase tracking-widest text-warning-400">
          Rule-based
        </span>
      </div>

      {wave && (
        <EvidenceRow
          icon="🌊"
          title="Wave"
          value={`${wave.seaState.label} (${wave.evidence.inputValue})`}
          range={`WMO ${wave.evidence.ruleBand.replace(/^[^:]*:\s*/, '')}`}
          result={wave.evidence.result}
          badge="DEMO INPUT"
        />
      )}
      {wind && (
        <EvidenceRow
          icon="🌬"
          title="Wind"
          value={`${wind.evidence.inputValue} ≈ ${wind.knots.toFixed(1)} kt`}
          range={`Beaufort F${wind.beaufort.force}`}
          result={wind.evidence.result}
          badge="DEMO INPUT"
        />
      )}
      {geo && (
        <EvidenceRow
          icon="☀"
          title="Geomagnetic"
          value={`Kp ${geo.evidence.inputValue}`}
          range={`NOAA/GFZ: ${geo.evidence.ruleBand.replace(/^[^:]*:\s*/, '')}`}
          result={geo.evidence.result}
          badge="DEMO INPUT"
        />
      )}
      {comm ? (
        <EvidenceRow
          icon="📡"
          title="Communication"
          value={`${comm.evidence.packetsSent} sent · ${comm.evidence.packetsReceived} recv · ${comm.evidence.packetsLost} lost · ${comm.evidence.inputValue}`}
          range="Live packet-loss calculation"
          result={comm.label}
          badge="LIVE SENSOR DATA"
        />
      ) : (
        <EvidenceRow
          icon="📡"
          title="Communication"
          value="Awaiting live ESP32 telemetry"
          range="Computed from real packets only"
          result="—"
          badge="LIVE SENSOR DATA"
        />
      )}

      <p className="mt-2 text-[10px] leading-relaxed text-mist-600">
        All classifications are computed by documented rules from measured/input telemetry and
        published reference ranges (WMO sea state, Beaufort scale, NOAA/GFZ Kp bands) — never
        assigned manually. Use the WHY? controls above to inspect any single evaluation.
      </p>
    </div>
  )
}
