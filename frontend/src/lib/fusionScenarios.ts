/**
 * Shared scenario presets — Calm / Moderate / Storm — for each fusion input
 * module. Used by both the Fusion Dashboard (Sprint 4) and Mission Control
 * (Sprint 5) so simulation buttons behave identically everywhere rather than
 * drifting between two hand-maintained copies.
 *
 * Each preset sets EVERY underlying field consistently, not just one or two —
 * see docs/fusion-engine.md §11 for why that matters (a real inconsistent-
 * input bug was found and fixed during Sprint 4 demo testing).
 *
 * Preset values are chosen to be CONSISTENT WITH THE DOCUMENTED
 * CLASSIFICATION RULES (see lib/classifications.ts):
 * - Wave height follows the WMO sea-state table:   Calm → Smooth (≤0.5 m),
 *   Moderate → Moderate band (1.25–2.5 m), Storm → High band (6–9 m).
 * - Wind follows the Beaufort scale:               Calm → F2 Light breeze,
 *   Moderate → F5 Fresh breeze,           Storm → F9 Strong gale.
 * - Kp follows the NOAA/GFZ activity bands:        Calm → Quiet (<2),
 *   Moderate → Active (3–5),              Storm → Severe storm (G4, 8–9).
 * A preset label never contradicts what the rules say about its values.
 */

export interface WaveScenarioValues {
  [key: string]: number
  wave_height_m: number
  dominant_wave_period_s: number
  wind_speed_mps: number
  atmospheric_pressure_hpa: number
  wave_height_rolling_mean_m: number
  wave_height_rolling_std_m: number
  wave_energy: number
  pressure_trend_hpa_per_hr: number
  wind_trend_mps_per_hr: number
}

export interface GeomagneticScenarioValues {
  [key: string]: number
  magnetic_intensity_nt: number
  magnetic_anomaly_nt: number
  kp_index: number
  magnetic_deviation_score: number
  kp_rate_of_change: number
  intensity_rolling_mean_nt: number
}

export interface CommunicationScenarioValues {
  [key: string]: number
  latency_ms: number
  packet_loss_pct: number
  signal_strength_dbm: number
  dropout_duration_s: number
  reliability_score: number
  rolling_dropout_rate: number
}

export type ScenarioLevel = 'Calm' | 'Moderate' | 'Storm'
export const SCENARIO_LEVELS: ScenarioLevel[] = ['Calm', 'Moderate', 'Storm']

export const WAVE_SCENARIOS: Record<ScenarioLevel, WaveScenarioValues> = {
  // 0.30 m = WMO sea state 2 "Smooth"; 2.5 m/s ≈ 4.9 kt = Beaufort F2 "Light breeze".
  Calm: {
    wave_height_m: 0.3,
    dominant_wave_period_s: 6.0,
    wind_speed_mps: 2.5,
    atmospheric_pressure_hpa: 1021.0,
    wave_height_rolling_mean_m: 0.3,
    wave_height_rolling_std_m: 0.04,
    wave_energy: 0.05,
    pressure_trend_hpa_per_hr: 0.0,
    wind_trend_mps_per_hr: 0.0,
  },
  // 1.80 m = WMO sea state 4 "Moderate" (1.25–2.5 m); 10 m/s ≈ 19.4 kt = F5 "Fresh breeze".
  Moderate: {
    wave_height_m: 1.8,
    dominant_wave_period_s: 8.0,
    wind_speed_mps: 10.0,
    atmospheric_pressure_hpa: 1012.0,
    wave_height_rolling_mean_m: 1.75,
    wave_height_rolling_std_m: 0.25,
    wave_energy: 1.7,
    pressure_trend_hpa_per_hr: -0.5,
    wind_trend_mps_per_hr: 1.0,
  },
  // 7.00 m = WMO sea state 7 "High" (6–9 m); 22 m/s ≈ 42.8 kt = F9 "Strong gale".
  Storm: {
    wave_height_m: 7.0,
    dominant_wave_period_s: 10.0,
    wind_speed_mps: 22.0,
    atmospheric_pressure_hpa: 985.0,
    wave_height_rolling_mean_m: 6.5,
    wave_height_rolling_std_m: 0.8,
    wave_energy: 30.6,
    pressure_trend_hpa_per_hr: -4.0,
    wind_trend_mps_per_hr: 5.0,
  },
}

export const GEOMAGNETIC_SCENARIOS: Record<ScenarioLevel, GeomagneticScenarioValues> = {
  // Kp 1.5 < 2 → "Quiet" (NOAA/GFZ bands).
  Calm: {
    magnetic_intensity_nt: 50000.0,
    magnetic_anomaly_nt: 0.0,
    kp_index: 1.5,
    magnetic_deviation_score: 0.0,
    kp_rate_of_change: 0.0,
    intensity_rolling_mean_nt: 50000.0,
  },
  // Kp 4.5 → "Active" (3 ≤ Kp < 5) — elevated but below storm levels.
  Moderate: {
    magnetic_intensity_nt: 50500.0,
    magnetic_anomaly_nt: 500.0,
    kp_index: 4.5,
    magnetic_deviation_score: 0.01,
    kp_rate_of_change: 0.4,
    intensity_rolling_mean_nt: 50250.0,
  },
  // Kp 8.5 → "Severe storm (G4)" (8 ≤ Kp < 9).
  Storm: {
    magnetic_intensity_nt: 53500.0,
    magnetic_anomaly_nt: 3500.0,
    kp_index: 8.5,
    magnetic_deviation_score: 0.07,
    kp_rate_of_change: 1.5,
    intensity_rolling_mean_nt: 52000.0,
  },
}

/**
 * DEMO INPUT only — these values feed the fusion prediction engine.
 * The LIVE communication status shown on the dashboard is never derived from
 * them: it is computed from real ESP32 packet counters via
 * GET /hardware/packet-loss (see lib/classifications.ts).
 */
export const COMMUNICATION_SCENARIOS: Record<ScenarioLevel, CommunicationScenarioValues> = {
  Calm: {
    latency_ms: 400.0,
    packet_loss_pct: 0.5,
    signal_strength_dbm: -75.0,
    dropout_duration_s: 0.0,
    reliability_score: 0.95,
    rolling_dropout_rate: 0.0,
  },
  Moderate: {
    // packet_loss stays at 15.0 (a Moderate-level loss), but the other
    // communication fields were lowered from the old values (latency 900,
    // signal -95, dropout 30, reliability 0.55, rolling 0.15) because the
    // trained Random Forest classified that combination as 100% failure,
    // which fused to HIGH instead of MODERATE. These values keep the engine
    // inside its MODERATE failure-probability band (~0.63).
    latency_ms: 450.0,
    packet_loss_pct: 15.0,
    signal_strength_dbm: -80.0,
    dropout_duration_s: 10.0,
    reliability_score: 0.9,
    rolling_dropout_rate: 0.05,
  },
  Storm: {
    latency_ms: 2200.0,
    packet_loss_pct: 85.0,
    signal_strength_dbm: -115.0,
    dropout_duration_s: 400.0,
    reliability_score: 0.08,
    rolling_dropout_rate: 0.6,
  },
}
