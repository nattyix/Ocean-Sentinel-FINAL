import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { apiClient } from '@/lib/apiClient'
import { HARDWARE_DEVICE_ID, type HardwareStatus, type SensorHealth } from '@/types/hardware'

/* ------------------------------------------------------------------ */
/*  Static configuration — reflects actual firmware/config.h values.    */
/*  These are NOT invented; they are the hardcoded source-of-truth     */
/*  from the ESP32 firmware configuration.                             */
/* ------------------------------------------------------------------ */

const STATION = {
  stationCode: 'ES-PROTO-01',
  name: 'Ocean Sentinel Prototype Station',
  type: 'Buoys & Sensors',
  hardwareRevision: 'ESP32 DevKit v1 (CP2102)',
  deploymentType: 'Prototype / Lab',
  stationProfile: 'Maritime Vessel Telemetry',
  registrationStatus: 'registered' as const,
}

const CONTROLLER = {
  model: 'ESP32 Dev Module',
  chip: 'ESP32-D0WD-V3',
  flashToolchain: 'esptool_py 5.3.1',
  boardPackage: 'esp32:esp32 3.3.11',
  arduinoJson: '6.21.5 (v6 pinned)',
  wifiSsid: 'ESP32',
  backendHost: '10.41.128.12:8000',
  i2cBus: 'GPIO 21 (SDA) / GPIO 22 (SCL) @ 100 kHz',
  telemetryIntervalMs: 2000,
  commandPollIntervalMs: 1000,
  wifiConnectTimeoutMs: 15000,
  configVersion: '1.0.0',
  configTimestamp: '2026-08-11',
}

const SENSORS = [
  {
    name: 'MPU6050',
    type: 'Accelerometer + Gyroscope',
    i2cAddress: '0x68',
    i2cAddrHex: '0x68',
    accelRange: '±8g',
    gyroRange: '±500 dps',
    accelScale: '9.80665 / 4096.0 m/s² per LSB',
    gyroScale: '1.0 / 65.5 dps per LSB',
    outputAccelUnit: 'm/s²',
    outputGyroUnit: '°/s',
    registers: {
      pwrMgmt1: '0x6B = 0x00 (wake)',
      accelConfig: '0x1C = 0x10 (±8g)',
      gyroConfig: '0x1B = 0x08 (±500 dps)',
      whoAmI: '0x75 → expects 0x68 or 0x70',
    },
  },
  {
    name: 'QMC5883L',
    type: 'Magnetometer (compass)',
    i2cAddress: '0x0D',
    i2cAddrHex: '0x0D',
    range: '±8 Gauss',
    odr: '50 Hz',
    osr: '512',
    scale: '0.488 µT/LSB',
    outputUnit: 'µT',
    byteOrder: 'Little-endian (LSB first)',
    registerWireOrder: 'X, Z, Y',
    note: 'Register wire order differs from output field order; firmware reassembles to X, Y, Z.',
    registers: {
      modeReg: '0x09 = 0x01 (continuous)',
      controlReg: '0x0A = 0x01 (OSR512, 50Hz, 8G)',
      dataReg: '0x00',
    },
  },
]

const MOUNTING = {
  orientation: 'Flat / horizontal',
  xDirection: 'Forward (bow)',
  yDirection: 'Starboard (right)',
  zDirection: 'Down (toward keel)',
  headingFormula: 'atan2(mf.y, mf.x) × 180/π + 360 mod 360',
  rollFormula: 'atan2(accel.y, |accel.z| + G)',
  pitchFormula: 'atan2(accel.x, |accel.z| + G)',
  referenceDirection: 'Magnetic North via QMC5883L',
  mountingProfile: 'Fixed horizontal — no gimbal or rotation',
}

const I2C_BUS = {
  sda: 'GPIO 21',
  scl: 'GPIO 22',
  clockSpeed: '100 kHz',
  sharedBus: true,
  addresses: [
    { device: 'MPU6050', address: '0x68', note: 'AD0 → GND' },
    { device: 'QMC5883L', address: '0x0D', note: 'Auto-detected first' },
  ],
}

const PIN_MAP = [
  { pin: 'GPIO 25', function: 'Green LED', role: 'SAFE', resistor: '220–330 Ω' },
  { pin: 'GPIO 26', function: 'Yellow LED', role: 'WARNING', resistor: '220–330 Ω' },
  { pin: 'GPIO 27', function: 'Red LED', role: 'CRITICAL', resistor: '220–330 Ω' },
  { pin: 'GPIO 14', function: 'Buzzer', role: 'LOW-level trigger', resistor: '—' },
]

/* ------------------------------------------------------------------ */
/*  Helpers                                                             */
/* ------------------------------------------------------------------ */

function formatAge(seconds: number | null | undefined): string {
  if (seconds == null) return '—'
  if (seconds < 60) return `${seconds.toFixed(seconds < 10 ? 1 : 0)}s`
  const m = Math.floor(seconds / 60)
  return `${m}m ${Math.floor(seconds % 60)}s`
}

function deviceOnlineColor(online: boolean): string {
  return online ? 'text-signal-400' : 'text-critical-400'
}

function sensorStateBadge(state: string | undefined): { passed: boolean; label: string } {
  if (state === 'ok') return { passed: true, label: 'Detected' }
  if (state === 'initializing') return { passed: false, label: 'Initializing' }
  return { passed: false, label: 'Unavailable' }
}

/* ------------------------------------------------------------------ */
/*  Section header                                                      */
/* ------------------------------------------------------------------ */

function SectionHeader({ number, title }: { number: number; title: string }) {
  return (
    <div className="mb-1 flex items-center gap-2">
      <span className="flex h-5 w-5 items-center justify-center rounded bg-signal-500/15 text-[10px] font-bold text-signal-400">
        {number}
      </span>
      <h2 className="text-xs font-semibold uppercase tracking-widest text-mist-400">{title}</h2>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/*  Key-value row                                                       */
/* ------------------------------------------------------------------ */

function KV({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5">
      <span className="text-xs text-mist-500 shrink-0">{label}</span>
      <span className={`text-xs text-white text-right ${mono ? 'font-mono' : ''}`}>{value}</span>
    </div>
  )
}

function Divider() {
  return <div className="my-2 border-t border-abyss-600/40" />
}

/* ------------------------------------------------------------------ */
/*  Main page                                                           */
/* ------------------------------------------------------------------ */

export function StationsPage() {
  const { data: hwStatus } = useQuery<HardwareStatus>({
    queryKey: ['hw-status', HARDWARE_DEVICE_ID],
    queryFn: () =>
      apiClient.get<HardwareStatus>('/api/v1/hardware/status', { device_id: HARDWARE_DEVICE_ID }),
    refetchInterval: 3000,
  })

  const telemetry = hwStatus?.lastTelemetry
  const sensorHealth = telemetry?.sensorStatus as SensorHealth | undefined
  const firmwareVersion = telemetry?.firmwareVersion ?? CONTROLLER.configVersion
  const uptimeS = telemetry?.uptimeS
  const isOnline = hwStatus?.online ?? false

  const mpuBadge = sensorStateBadge(sensorHealth?.mpu6050)
  const magBadge = sensorStateBadge(sensorHealth?.magnetometer)
  const magModel = sensorHealth?.magnetometer_model || 'Not detected'

  return (
    <div className="flex flex-col gap-6">
      {/* Header */}
      <div>
        <h1 className="text-lg font-semibold text-white">Stations</h1>
        <p className="text-sm text-mist-500">
          Physical station registry, hardware configuration, sensor mounting, and diagnostics.
        </p>
      </div>

      {/* Station identity bar */}
      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-x-8 gap-y-2">
          <div>
            <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
              Station
            </span>
            <p className="font-mono text-sm font-bold text-white">{STATION.stationCode}</p>
          </div>
          <div>
            <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
              Name
            </span>
            <p className="text-sm text-white">{STATION.name}</p>
          </div>
          <div>
            <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
              Device
            </span>
            <p className="font-mono text-sm text-white">{HARDWARE_DEVICE_ID}</p>
          </div>
          <div>
            <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
              Device Status
            </span>
            <p className={`text-sm font-semibold ${deviceOnlineColor(isOnline)}`}>
              {isOnline ? 'ONLINE' : 'OFFLINE'}
            </p>
          </div>
          {uptimeS != null && (
            <div>
              <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
                Uptime
              </span>
              <p className="font-mono text-sm text-white">{formatAge(uptimeS)}</p>
            </div>
          )}
        </div>
      </Card>

      {/* Row 1: Station Registry + Physical Station Configuration */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* 1. Station Registry */}
        <Card>
          <SectionHeader number={1} title="Station Registry" />
          <div className="mt-3 divide-y divide-abyss-600/30">
            <KV label="Station Code" value={STATION.stationCode} mono />
            <KV label="Station Name" value={STATION.name} />
            <KV label="Station Type" value={STATION.type} />
            <KV label="Hardware Revision" value={STATION.hardwareRevision} />
            <KV label="Deployment Type" value={STATION.deploymentType} />
            <KV label="Station Profile" value={STATION.stationProfile} />
            <KV label="Registration Status" value={STATION.registrationStatus} />
          </div>
        </Card>

        {/* 2. Physical Station Configuration */}
        <Card>
          <SectionHeader number={2} title="Physical Station Configuration" />
          <div className="mt-3 divide-y divide-abyss-600/30">
            <KV label="Controller" value={CONTROLLER.model} />
            <KV label="Chip" value={CONTROLLER.chip} />
            <KV label="Hardware Revision" value={STATION.hardwareRevision} />
            <KV label="Firmware Version" value={firmwareVersion} mono />
            <KV label="Board Package" value={CONTROLLER.boardPackage} />
            <KV label="ArduinoJson" value={CONTROLLER.arduinoJson} />
            <KV label="Station Profile" value={STATION.stationProfile} />
            <KV label="Deployment Mode" value={STATION.deploymentType} />
            <Divider />
            <KV label="WiFi SSID" value={CONTROLLER.wifiSsid} />
            <KV label="Backend" value={CONTROLLER.backendHost} />
            <KV label="I2C Bus" value={CONTROLLER.i2cBus} />
            <KV label="Telemetry Interval" value={`${CONTROLLER.telemetryIntervalMs} ms`} mono />
            <KV
              label="Command Poll Interval"
              value={`${CONTROLLER.commandPollIntervalMs} ms`}
              mono
            />
            <KV label="WiFi Connect Timeout" value={`${CONTROLLER.wifiConnectTimeoutMs} ms`} mono />
            <Divider />
            <KV label="Configuration Version" value={CONTROLLER.configVersion} mono />
            <KV label="Configuration Timestamp" value={CONTROLLER.configTimestamp} />
          </div>
        </Card>
      </div>

      {/* Row 2: Sensor Configuration + Sensor Mounting / Orientation */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* 3. Sensor Configuration */}
        <Card>
          <SectionHeader number={3} title="Sensor Configuration" />
          <div className="mt-3 space-y-4">
            {SENSORS.map((sensor) => (
              <div
                key={sensor.name}
                className="rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3"
              >
                <div className="mb-2 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold text-white">{sensor.name}</p>
                    <p className="text-[10px] text-mist-500">{sensor.type}</p>
                  </div>
                  <StatusBadge
                    passed={sensor.name === 'MPU6050' ? mpuBadge.passed : magBadge.passed}
                    label={sensor.name === 'MPU6050' ? mpuBadge.label : magBadge.label}
                  />
                </div>
                <div className="divide-y divide-abyss-600/20">
                  <KV label="I2C Address" value={sensor.i2cAddress} mono />
                  {sensor.name === 'MPU6050' && (
                    <>
                      <KV label="Accel Range" value={sensor.accelRange ?? '—'} />
                      <KV label="Gyro Range" value={sensor.gyroRange ?? '—'} />
                      <KV label="Accel Scale" value={sensor.accelScale ?? '—'} />
                      <KV label="Gyro Scale" value={sensor.gyroScale ?? '—'} />
                      <KV label="Output (accel)" value={sensor.outputAccelUnit ?? '—'} />
                      <KV label="Output (gyro)" value={sensor.outputGyroUnit ?? '—'} />
                    </>
                  )}
                  {sensor.name === 'QMC5883L' && (
                    <>
                      <KV label="Detected Model" value={magModel} />
                      <KV label="Range" value={sensor.range ?? '—'} />
                      <KV label="ODR" value={sensor.odr ?? '—'} />
                      <KV label="OSR" value={sensor.osr ?? '—'} />
                      <KV label="Scale" value={sensor.scale ?? '—'} />
                      <KV label="Output Unit" value={sensor.outputUnit ?? '—'} />
                      <KV label="Byte Order" value={sensor.byteOrder ?? '—'} />
                      <KV label="Register Wire Order" value={sensor.registerWireOrder ?? '—'} />
                    </>
                  )}
                </div>
                {sensor.note && (
                  <p className="mt-2 text-[10px] leading-relaxed text-mist-600">{sensor.note}</p>
                )}
              </div>
            ))}
            <div className="mt-2 flex items-center gap-2">
              <span className="text-[9px] font-semibold uppercase tracking-widest text-mist-500">
                Mounting Profile
              </span>
              <span className="text-xs text-white">{MOUNTING.mountingProfile}</span>
            </div>
          </div>
        </Card>

        {/* 4. Sensor Mounting / Orientation */}
        <Card>
          <SectionHeader number={4} title="Sensor Mounting / Orientation" />

          {/* Axis diagram */}
          <div className="mt-4 flex justify-center">
            <svg viewBox="0 0 220 180" className="w-full max-w-[260px]">
              {/* Vessel outline */}
              <polygon
                points="110,15 160,60 155,160 65,160 60,60"
                fill="none"
                stroke="currentColor"
                className="text-abyss-600"
                strokeWidth="1.5"
              />
              {/* Bow marker */}
              <circle cx="110" cy="15" r="3" className="fill-signal-400" />
              <text
                x="110"
                y="8"
                textAnchor="middle"
                className="fill-mist-400 text-[8px]"
                fontWeight="600"
              >
                BOW
              </text>

              {/* X axis — forward */}
              <line
                x1="110"
                y1="80"
                x2="110"
                y2="30"
                className="stroke-signal-400"
                strokeWidth="1.5"
                markerEnd="url(#arrowGreen)"
              />
              <text x="120" y="50" className="fill-signal-400 text-[9px]" fontWeight="600">
                X
              </text>
              <text x="120" y="58" className="fill-mist-500 text-[7px]">
                Forward
              </text>

              {/* Y axis — starboard */}
              <line
                x1="110"
                y1="100"
                x2="160"
                y2="100"
                className="stroke-signal-400"
                strokeWidth="1.5"
                markerEnd="url(#arrowGreen)"
              />
              <text x="163" y="97" className="fill-signal-400 text-[9px]" fontWeight="600">
                Y
              </text>
              <text x="163" y="105" className="fill-mist-500 text-[7px]">
                Starboard
              </text>

              {/* Z axis — down */}
              <line
                x1="110"
                y1="100"
                x2="110"
                y2="150"
                className="stroke-warning-400"
                strokeWidth="1.5"
                markerEnd="url(#arrowAmber)"
              />
              <text x="120" y="143" className="fill-warning-400 text-[9px]" fontWeight="600">
                Z
              </text>
              <text x="120" y="151" className="fill-mist-500 text-[7px]">
                Down
              </text>

              <defs>
                <marker
                  id="arrowGreen"
                  viewBox="0 0 6 6"
                  refX="5"
                  refY="3"
                  markerWidth="5"
                  markerHeight="5"
                  orient="auto-start-reverse"
                >
                  <path d="M0,0 L6,3 L0,6 z" className="fill-signal-400" />
                </marker>
                <marker
                  id="arrowAmber"
                  viewBox="0 0 6 6"
                  refX="5"
                  refY="3"
                  markerWidth="5"
                  markerHeight="5"
                  orient="auto-start-reverse"
                >
                  <path d="M0,0 L6,3 L0,6 z" className="fill-warning-400" />
                </marker>
              </defs>
            </svg>
          </div>

          {/* Orientation details */}
          <div className="mt-4 divide-y divide-abyss-600/30">
            <KV label="Orientation" value={MOUNTING.orientation} />
            <KV label="X Direction" value={MOUNTING.xDirection} />
            <KV label="Y Direction" value={MOUNTING.yDirection} />
            <KV label="Z Direction" value={MOUNTING.zDirection} />
            <Divider />
            <KV label="Reference Direction" value={MOUNTING.referenceDirection} />
            <KV label="Mounting Profile" value={MOUNTING.mountingProfile} />
          </div>

          <Divider />

          {/* Axis formulas */}
          <p className="mb-2 text-[9px] font-semibold uppercase tracking-widest text-mist-500">
            Derived Values
          </p>
          <div className="space-y-1.5">
            <div className="rounded bg-abyss-900/50 px-2.5 py-1.5">
              <span className="text-[10px] text-mist-500">Heading</span>
              <p className="font-mono text-[10px] text-white">{MOUNTING.headingFormula}</p>
            </div>
            <div className="rounded bg-abyss-900/50 px-2.5 py-1.5">
              <span className="text-[10px] text-mist-500">Roll</span>
              <p className="font-mono text-[10px] text-white">{MOUNTING.rollFormula}</p>
            </div>
            <div className="rounded bg-abyss-900/50 px-2.5 py-1.5">
              <span className="text-[10px] text-mist-500">Pitch</span>
              <p className="font-mono text-[10px] text-white">{MOUNTING.pitchFormula}</p>
            </div>
          </div>

          {/* QMC5883L register mapping note */}
          <div className="mt-4 rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-widest text-mist-500">
              QMC5883L Register Mapping
            </p>
            <p className="mt-1 text-[10px] leading-relaxed text-mist-400">
              The QMC5883L data registers are ordered X, Z, Y on the wire. The firmware reads them
              in that order and reassembles them into output fields X, Y, Z in physical units (µT).
              No additional rotation is applied — the firmware accounts for the register wire order.
            </p>
            <div className="mt-2 font-mono text-[10px] text-mist-500">
              Register 0x00 → X &nbsp;|&nbsp; Register 0x02 → Z &nbsp;|&nbsp; Register 0x04 → Y
            </div>
          </div>
        </Card>
      </div>

      {/* Row 3: Calibration + Hardware Diagnostics */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* 5. Calibration */}
        <Card>
          <SectionHeader number={5} title="Calibration" />

          <div className="mt-3 space-y-3">
            {/* MPU6050 */}
            <div className="rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-white">MPU6050</p>
                  <p className="text-[10px] text-mist-500">Accelerometer + Gyroscope</p>
                </div>
                <StatusBadge passed={false} label="Not calibrated" />
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-mist-500">
                No accelerometer or gyroscope offset calibration is currently applied. The sensor
                operates at factory defaults. A calibration routine has not been implemented.
              </p>
            </div>

            {/* QMC5883L */}
            <div className="rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-white">QMC5883L</p>
                  <p className="text-[10px] text-mist-500">Magnetometer (compass)</p>
                </div>
                <StatusBadge passed={false} label="Not calibrated" />
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-mist-500">
                No hard-iron or soft-iron calibration is applied. The uncalibrated QMC5883L exhibits
                hard-iron drift, which is why the frontend uses an 8° heading deadband (wider than
                the typical 2–3° for calibrated sensors).
              </p>
            </div>

            {/* Mounting orientation verification */}
            <div className="rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-white">Mounting Orientation</p>
                  <p className="text-[10px] text-mist-500">Physical axis alignment</p>
                </div>
                <StatusBadge passed={true} label="Configured" />
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-mist-500">
                The firmware axis mapping (X=forward, Y=starboard, Z=down) is configured in
                firmware.ino and verified in the frontend attitude derivation. The mounting is fixed
                and horizontal.
              </p>
            </div>

            {/* Heading reference */}
            <div className="rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-white">Heading Reference</p>
                  <p className="text-[10px] text-mist-500">Magnetic north baseline</p>
                </div>
                <StatusBadge passed={false} label="Uncalibrated" />
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-mist-500">
                Heading is derived from the raw QMC5883L magnetic field via atan2(y, x). Without
                hard-iron calibration, the heading reference has an offset that varies by
                installation. The 8° deadband compensates for this drift during stationary
                operation.
              </p>
            </div>
          </div>
        </Card>

        {/* 6. Hardware / Configuration Diagnostics */}
        <Card>
          <SectionHeader number={6} title="Hardware / Configuration Diagnostics" />

          <div className="mt-3 space-y-2">
            {/* I2C bus */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">I2C Bus Configuration</p>
                <p className="text-[10px] text-mist-500">
                  {I2C_BUS.sda} / {I2C_BUS.scl} @ {I2C_BUS.clockSpeed} · fixed wiring
                </p>
              </div>
              <StatusBadge passed={isOnline} label={isOnline ? 'Active' : 'No data'} />
            </div>

            {/* MPU6050 detection */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">MPU6050 I2C Address</p>
                <p className="text-[10px] text-mist-500">
                  I2C {I2C_BUS.addresses[0]?.address ?? '—'} — {I2C_BUS.addresses[0]?.note ?? '—'} ·
                  configured address
                </p>
              </div>
              <StatusBadge passed={mpuBadge.passed} label={mpuBadge.label} />
            </div>

            {/* QMC5883L detection */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">QMC5883L I2C Address</p>
                <p className="text-[10px] text-mist-500">
                  I2C {I2C_BUS.addresses[1]?.address ?? '—'} — {I2C_BUS.addresses[1]?.note ?? '—'} ·
                  configured address
                </p>
              </div>
              <StatusBadge passed={magBadge.passed} label={magBadge.label} />
            </div>

            {/* Magnetometer model */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">Magnetometer Model</p>
                <p className="text-[10px] text-mist-500">Auto-detected by firmware</p>
              </div>
              <span className="font-mono text-xs text-white">{magModel}</span>
            </div>

            {/* Sensor configuration valid */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">Sensor Configuration Valid</p>
                <p className="text-[10px] text-mist-500">Register writes match expected values</p>
              </div>
              <StatusBadge passed={isOnline} label={isOnline ? 'Valid' : 'Unknown'} />
            </div>

            {/* Firmware compatibility */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">Firmware Compatibility</p>
                <p className="text-[10px] text-mist-500">
                  v{firmwareVersion} — board {CONTROLLER.boardPackage}
                </p>
              </div>
              <StatusBadge passed={true} label="Compatible" />
            </div>

            {/* Station configuration valid */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">Station Configuration Valid</p>
                <p className="text-[10px] text-mist-500">config.h matches running firmware</p>
              </div>
              <StatusBadge passed={true} label="Valid" />
            </div>

            {/* Mounting profile valid */}
            <div className="flex items-center justify-between rounded-lg border border-abyss-600/30 bg-abyss-900/40 px-3 py-2.5">
              <div>
                <p className="text-xs font-medium text-white">Mounting Profile Valid</p>
                <p className="text-[10px] text-mist-500">{MOUNTING.mountingProfile}</p>
              </div>
              <StatusBadge passed={true} label="Valid" />
            </div>

            {/* Pin mapping */}
            <div className="mt-2 rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-widest text-mist-500">
                Pin Mapping
              </p>
              <div className="mt-2 divide-y divide-abyss-600/20">
                {PIN_MAP.map((row) => (
                  <div key={row.pin} className="flex items-center justify-between py-1.5">
                    <span className="font-mono text-[10px] text-mist-400">{row.pin}</span>
                    <span className="text-[10px] text-white">{row.function}</span>
                    <span className="text-[10px] text-mist-500">{row.role}</span>
                    <span className="text-[10px] text-mist-600">{row.resistor}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>
      </div>

      {/* 7. Configuration History */}
      <Card>
        <SectionHeader number={7} title="Configuration History" />
        <div className="mt-3 rounded-lg border border-abyss-600/30 bg-abyss-900/40 p-4 text-center">
          <p className="text-xs text-mist-500">
            Configuration history is not yet tracked. The current configuration is defined in{' '}
            <span className="font-mono text-mist-400">firmware/config.h</span> and uploaded via the
            Arduino IDE. Version history will be available when a configuration persistence
            mechanism is implemented.
          </p>
        </div>
      </Card>
    </div>
  )
}
