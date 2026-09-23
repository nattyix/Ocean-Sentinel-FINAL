/**
 * Shared scenario presets — Calm / Moderate / Storm — for each fusion input.
 *
 * Wave and communication presets preserve the existing documented demo
 * behaviour. Geomagnetic presets follow the current 9-feature model contract.
 *
 * IMPORTANT:
 * Kp is displayed as classification evidence/demo context.
 * The current geomagnetic model does NOT use Kp as a model feature.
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
  magnetic_x_nt: number
  magnetic_y_nt: number
  magnetic_z_nt: number
  magnetic_change_nt: number
  magnetic_rate_nt_per_min: number
  intensity_rolling_mean_nt: number
  intensity_rolling_std_nt: number
  intensity_deviation_from_rolling_mean_nt: number

  // Demo/classification context only — NOT sent as a model feature.
  kp_index: number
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

export const SCENARIO_LEVELS: ScenarioLevel[] = [
  'Calm',
  'Moderate',
  'Storm',
]

export const WAVE_SCENARIOS: Record<
  ScenarioLevel,
  WaveScenarioValues
> = {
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

export const GEOMAGNETIC_SCENARIOS: Record<
  ScenarioLevel,
  GeomagneticScenarioValues
> = {
  Calm: {
    magnetic_intensity_nt: 50000.0,
    magnetic_x_nt: 20400.0,
    magnetic_y_nt: 3000.0,
    magnetic_z_nt: 45500.0,
    magnetic_change_nt: 0.05,
    magnetic_rate_nt_per_min: 0.05,
    intensity_rolling_mean_nt: 50000.0,
    intensity_rolling_std_nt: 0.8,
    intensity_deviation_from_rolling_mean_nt: 0.0,
    kp_index: 1.5,
  },

  Moderate: {
    magnetic_intensity_nt: 50500.0,
    magnetic_x_nt: 20600.0,
    magnetic_y_nt: 3050.0,
    magnetic_z_nt: 45900.0,
    magnetic_change_nt: 2.5,
    magnetic_rate_nt_per_min: 2.5,
    intensity_rolling_mean_nt: 50250.0,
    intensity_rolling_std_nt: 8.0,
    intensity_deviation_from_rolling_mean_nt: 250.0,
    kp_index: 4.5,
  },

  Storm: {
    magnetic_intensity_nt: 53500.0,
    magnetic_x_nt: 21800.0,
    magnetic_y_nt: 3300.0,
    magnetic_z_nt: 48800.0,
    magnetic_change_nt: 25.0,
    magnetic_rate_nt_per_min: 25.0,
    intensity_rolling_mean_nt: 52000.0,
    intensity_rolling_std_nt: 120.0,
    intensity_deviation_from_rolling_mean_nt: 1500.0,
    kp_index: 8.5,
  },
}

/**
 * DEMO INPUT only.
 *
 * These values feed the Fusion prediction engine.
 * Live communication status is computed independently from the real ESP32
 * telemetry stream.
 */
export const COMMUNICATION_SCENARIOS: Record<
  ScenarioLevel,
  CommunicationScenarioValues
> = {
  Calm: {
    latency_ms: 400.0,
    packet_loss_pct: 0.5,
    signal_strength_dbm: -75.0,
    dropout_duration_s: 0.0,
    reliability_score: 0.95,
    rolling_dropout_rate: 0.0,
  },

  Moderate: {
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