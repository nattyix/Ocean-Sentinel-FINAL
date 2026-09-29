/**
 * Documented, rule-based environmental classifications with full evidence.
 *
 * Every classifier here returns not just a label but the complete chain:
 * INPUT → REFERENCE RULE → RANGE CHECK → RESULT, so the dashboard can show
 * exactly WHY a value received its classification (examiner-facing evidence,
 * not folklore). No value is labelled by hand — labels always come from
 * evaluating the documented ranges below.
 *
 * References:
 * - WMO sea state codes (WMO 3700 / marine services FAQ): wave height in m.
 * - Beaufort wind scale (NOAA/NWS): wind speed converted m/s → knots.
 * - Kp index geomagnetic activity (NOAA Space Weather G-scale / GFZ).
 * - Live communication health reuses the dashboard's existing packet-loss
 *   thresholds (≤5% healthy, ≤20% degraded, >20% critical, stale = lost).
 */

export interface ClassificationEvidence {
  /** What was measured, e.g. "Wave Height". */
  inputLabel: string
  /** Formatted measured value, e.g. "1.50 m". */
  inputValue: string
  /** The documented reference used, e.g. "WMO Sea State Classification". */
  reference: string
  /** The matching rule band, e.g. "Moderate range: 1.25 – 2.50 m". */
  ruleBand: string
  /** Plain-language evaluation, e.g. "1.50 m falls within 1.25 – 2.50 m". */
  evaluation: string
  /** Resulting classification, e.g. "MODERATE". */
  result: string
  /** Source citation for the rule. */
  source: string
}

/* ------------------------------------------------------------------ */
/* WMO sea state (wave height)                                         */
/* ------------------------------------------------------------------ */

export interface SeaStateClass {
  code: number
  label: string
  /** Inclusive lower bound (m). */
  min: number
  /** Inclusive upper bound (m); null = unbounded. */
  max: number | null
}

/** WMO sea state codes (WMO 3700). */
export const WMO_SEA_STATES: readonly SeaStateClass[] = [
  { code: 0, label: 'Calm (glassy)', min: 0, max: 0 },
  { code: 1, label: 'Calm (rippled)', min: 0, max: 0.1 },
  { code: 2, label: 'Smooth', min: 0.1, max: 0.5 },
  { code: 3, label: 'Slight', min: 0.5, max: 1.25 },
  { code: 4, label: 'Moderate', min: 1.25, max: 2.5 },
  { code: 5, label: 'Rough', min: 2.5, max: 4 },
  { code: 6, label: 'Very rough', min: 4, max: 6 },
  { code: 7, label: 'High', min: 6, max: 9 },
  { code: 8, label: 'Very high', min: 9, max: 14 },
  { code: 9, label: 'Phenomenal', min: 14, max: null },
]

const WMO_SOURCE = 'WMO Sea State Classification (WMO 3700)'

function formatM(m: number): string {
  return `${m.toFixed(2)} m`
}

function formatRange(min: number, max: number | null): string {
  if (min === 0 && max === 0) return '0 m'
  if (max === null) return `> ${formatM(min)}`
  return `${formatM(min)} – ${formatM(max)}`
}

/** Classify significant wave height (m) against the WMO sea-state table. */
export function classifySeaState(waveHeightM: number): {
  seaState: SeaStateClass
  evidence: ClassificationEvidence
} {
  const clamped = Math.max(0, waveHeightM)
  const seaState =
    WMO_SEA_STATES.find((s) => s.max !== null && clamped <= s.max) ??
    WMO_SEA_STATES[WMO_SEA_STATES.length - 1]!

  return {
    seaState,
    evidence: {
      inputLabel: 'Wave Height',
      inputValue: formatM(clamped),
      reference: WMO_SOURCE,
      ruleBand: `${seaState.label} range: ${formatRange(seaState.min, seaState.max)}`,
      evaluation: `${formatM(clamped)} falls within ${formatRange(seaState.min, seaState.max)}`,
      result: seaState.label.toUpperCase(),
      source: `${WMO_SOURCE} — sea state code ${seaState.code}`,
    },
  }
}

/* ------------------------------------------------------------------ */
/* Beaufort scale (wind)                                               */
/* ------------------------------------------------------------------ */

export interface BeaufortClass {
  force: number
  label: string
  /** Inclusive lower bound (m/s). */
  minMps: number
  /** Exclusive upper bound (m/s); null = unbounded. */
  maxMps: number | null
}

const MPS_PER_KNOT = 0.514444
export function mpsToKnots(mps: number): number {
  return mps / MPS_PER_KNOT
}

/** Beaufort wind scale boundaries in m/s (NOAA/NWS). */
export const BEAUFORT_SCALE: readonly BeaufortClass[] = [
  { force: 0, label: 'Calm', minMps: 0, maxMps: 0.5 },
  { force: 1, label: 'Light air', minMps: 0.5, maxMps: 1.5 },
  { force: 2, label: 'Light breeze', minMps: 1.5, maxMps: 3.3 },
  { force: 3, label: 'Gentle breeze', minMps: 3.3, maxMps: 5.4 },
  { force: 4, label: 'Moderate breeze', minMps: 5.4, maxMps: 7.9 },
  { force: 5, label: 'Fresh breeze', minMps: 7.9, maxMps: 10.7 },
  { force: 6, label: 'Strong breeze', minMps: 10.7, maxMps: 13.8 },
  { force: 7, label: 'Near gale', minMps: 13.8, maxMps: 17.1 },
  { force: 8, label: 'Gale', minMps: 17.1, maxMps: 20.7 },
  { force: 9, label: 'Strong gale', minMps: 20.7, maxMps: 24.4 },
  { force: 10, label: 'Storm', minMps: 24.4, maxMps: 28.4 },
  { force: 11, label: 'Violent storm', minMps: 28.4, maxMps: 32.6 },
  { force: 12, label: 'Hurricane', minMps: 32.6, maxMps: null },
]

const BEAUFORT_SOURCE = 'Beaufort Wind Scale (NOAA National Weather Service)'

/** Classify wind speed (m/s) against the Beaufort scale via knot conversion. */
export function classifyBeaufort(windMps: number): {
  beaufort: BeaufortClass
  knots: number
  evidence: ClassificationEvidence
} {
  const clamped = Math.max(0, windMps)
  const knots = mpsToKnots(clamped)
  const beaufort =
    BEAUFORT_SCALE.find((b) => clamped < (b.maxMps ?? Number.POSITIVE_INFINITY)) ??
    BEAUFORT_SCALE[BEAUFORT_SCALE.length - 1]!

  const bandText =
    beaufort.maxMps === null
      ? `≥ ${beaufort.minMps.toFixed(1)} m/s`
      : `${beaufort.minMps.toFixed(1)} – ${beaufort.maxMps.toFixed(1)} m/s`

  return {
    beaufort,
    knots,
    evidence: {
      inputLabel: 'Wind Speed',
      inputValue: `${clamped.toFixed(2)} m/s`,
      reference: BEAUFORT_SOURCE,
      ruleBand: `Force ${beaufort.force} (${beaufort.label}) band: ${bandText} ≈ ${(beaufort.minMps / MPS_PER_KNOT).toFixed(0)}–${beaufort.maxMps === null ? '∞' : (beaufort.maxMps / MPS_PER_KNOT).toFixed(0)} kt`,
      evaluation: `${clamped.toFixed(2)} m/s ≈ ${knots.toFixed(1)} kt → Force ${beaufort.force}`,
      result: `FORCE ${beaufort.force} — ${beaufort.label.toUpperCase()}`,
      source: `${BEAUFORT_SOURCE} (conversion: 1 kt = 0.514 m/s)`,
    },
  }
}

/* ------------------------------------------------------------------ */
/* Kp geomagnetic classification                                       */
/* ------------------------------------------------------------------ */

export interface KpClass {
  label: string
  /** NOAA G-scale designation, empty when none applies. */
  noaaScale: string
  min: number
  max: number | null
}

/** Kp activity bands (NOAA Space Weather Scales / GFZ Kp index). */
export const KP_CLASSES: readonly KpClass[] = [
  { label: 'Quiet', noaaScale: '', min: 0, max: 2 },
  { label: 'Unsettled', noaaScale: '', min: 2, max: 3 },
  { label: 'Active', noaaScale: '', min: 3, max: 5 },
  { label: 'Minor storm', noaaScale: 'G1', min: 5, max: 6 },
  { label: 'Moderate storm', noaaScale: 'G2', min: 6, max: 7 },
  { label: 'Strong storm', noaaScale: 'G3', min: 7, max: 8 },
  { label: 'Severe storm', noaaScale: 'G4', min: 8, max: 9 },
  { label: 'Extreme storm', noaaScale: 'G5', min: 9, max: null },
]

const KP_SOURCE = 'Kp Geomagnetic Activity Classification (NOAA Space Weather Scales / GFZ)'

/** Classify a Kp index value. Kept fully separate from sea/wind terminology. */
export function classifyKp(kpIndex: number): {
  kpClass: KpClass
  evidence: ClassificationEvidence
} {
  const clamped = Math.min(9, Math.max(0, kpIndex))
  const kpClass =
    KP_CLASSES.find((k) => clamped < (k.max ?? Number.POSITIVE_INFINITY)) ??
    KP_CLASSES[KP_CLASSES.length - 1]!

  const bandText =
    kpClass.max === null ? `Kp ≥ ${kpClass.min}` : `${kpClass.min} ≤ Kp < ${kpClass.max}`

  return {
    kpClass,
    evidence: {
      inputLabel: 'Kp Index',
      inputValue: clamped.toFixed(1),
      reference: KP_SOURCE,
      ruleBand: `${kpClass.label}${kpClass.noaaScale ? ` (${kpClass.noaaScale})` : ''} band: ${bandText}`,
      evaluation: `Kp ${clamped.toFixed(1)} satisfies ${bandText}`,
      result: `${kpClass.label.toUpperCase()}${kpClass.noaaScale ? ` (${kpClass.noaaScale})` : ''}`,
      source: KP_SOURCE,
    },
  }
}

/* ------------------------------------------------------------------ */
/* Live communication health                                           */
/* ------------------------------------------------------------------ */

export interface LiveCommunicationInput {
  isConnected: boolean
  packetsSent: number
  packetsReceived: number
  packetsLost: number
  packetLossPct: number
}

export interface LiveCommunicationClassification {
  label: 'HEALTHY' | 'DEGRADED' | 'CRITICAL' | 'LINK LOST'
  evidence: ClassificationEvidence & {
    packetsSent: number
    packetsReceived: number
    packetsLost: number
  }
}

const COMM_SOURCE =
  'Live packet-loss calculation from ESP32 telemetry sequence numbers (dashboard thresholds: ≤5% healthy, ≤20% degraded, >20% critical)'

/**
 * Classify LIVE communication health from actual packet counters.
 * Never accepts manually entered loss values — callers must pass the stats
 * returned by GET /hardware/packet-loss.
 */
export function classifyLiveCommunication(
  stats: LiveCommunicationInput,
): LiveCommunicationClassification {
  const counters = {
    packetsSent: stats.packetsSent,
    packetsReceived: stats.packetsReceived,
    packetsLost: stats.packetsLost,
  }
  const base = {
    inputLabel: 'Packet Loss (live)',
    inputValue: `${stats.packetLossPct.toFixed(1)} %`,
    reference: COMM_SOURCE,
  }

  if (!stats.isConnected) {
    return {
      label: 'LINK LOST',
      evidence: {
        ...base,
        ...counters,
        ruleBand: 'No telemetry heartbeat within the online timeout window',
        evaluation: `${stats.packetsSent} sent, ${stats.packetsReceived} received — no recent packets`,
        result: 'LINK LOST',
        source: COMM_SOURCE,
      },
    }
  }

  const label =
    stats.packetLossPct <= 5 ? 'HEALTHY' : stats.packetLossPct <= 20 ? 'DEGRADED' : 'CRITICAL'
  return {
    label,
    evidence: {
      ...base,
      ...counters,
      ruleBand:
        stats.packetLossPct <= 5
          ? 'Healthy band: loss ≤ 5 %'
          : stats.packetLossPct <= 20
            ? 'Degraded band: 5 % < loss ≤ 20 %'
            : 'Critical band: loss > 20 %',
      evaluation: `${stats.packetsLost} of ${stats.packetsSent} packets lost (${stats.packetLossPct.toFixed(1)} %)`,
      result: label,
      source: COMM_SOURCE,
    },
  }
}
