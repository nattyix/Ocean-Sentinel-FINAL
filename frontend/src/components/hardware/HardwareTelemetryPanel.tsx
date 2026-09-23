import { Card } from '@/components/ui/Card'
import { Loading } from '@/components/ui/Loading'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { cn } from '@/lib/cn'
import type { HardwareStatus, SensorState, TelemetryOut } from '@/types/hardware'

interface HardwareTelemetryPanelProps {
  status: HardwareStatus | undefined
  telemetry: TelemetryOut[] | undefined
  isLoading: boolean
}

function SensorPill({ state, model }: { state: SensorState; model?: string }) {
  const label = state === 'ok' ? (model ? `${model} - connected` : 'Connected') : state
  return <StatusBadge passed={state === 'ok'} label={label} />
}

function AxisValue({ label, value, unit }: { label: string; value: number; unit: string }) {
  return (
    <div className="flex items-center justify-between border-b border-abyss-700/50 py-1.5 text-xs last:border-0">
      <span className="text-mist-500">{label}</span>
      <span className="font-mono text-mist-300">
        {value.toFixed(2)} <span className="text-mist-600">{unit}</span>
      </span>
    </div>
  )
}

export function HardwareTelemetryPanel({
  status,
  telemetry,
  isLoading,
}: HardwareTelemetryPanelProps) {
  const last = status?.lastTelemetry
  const latest = telemetry?.[0]
  const lastSeen =
    status?.lastSeen != null
      ? `${Math.max(0, Math.round(status.secondsSinceLastSeen ?? 0))}s ago`
      : 'never'

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-white">ESP32 - Vessel Telemetry</p>
        {isLoading && <Loading size="sm" label="" />}
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between text-sm">
          <span className="text-mist-400">{status?.deviceId ?? '-'}</span>
          <span
            className={cn(
              'flex items-center gap-2 text-xs font-medium',
              status?.online ? 'text-signal-400' : 'text-critical-400',
            )}
          >
            <span
              className={cn(
                'h-2 w-2 rounded-full',
                status?.online ? 'bg-signal-400' : 'bg-critical-400',
              )}
            />
            {status?.online ? 'ONLINE' : 'OFFLINE'}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs text-mist-500">
          <div>
            <p>Last update</p>
            <p className="text-mist-300">{status?.lastSeen ? lastSeen : '-'}</p>
          </div>
          <div>
            <p>Firmware</p>
            <p className="text-mist-300">{last?.firmwareVersion ?? '-'}</p>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <p className="text-[10px] uppercase tracking-widest text-mist-600">Sensor Status</p>
        <div className="flex flex-wrap gap-2">
          <SensorPill state={last?.sensorStatus.mpu6050 ?? 'unavailable'} />
          <SensorPill
            state={last?.sensorStatus.magnetometer ?? 'unavailable'}
            model={last?.sensorStatus.magnetometer_model}
          />
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <div>
          <p className="mb-1 text-[10px] uppercase tracking-widest text-mist-600">
            Acceleration (m/s2)
          </p>
          {latest ? (
            <>
              <AxisValue label="X" value={latest.accelerometer.x} unit="m/s2" />
              <AxisValue label="Y" value={latest.accelerometer.y} unit="m/s2" />
              <AxisValue label="Z" value={latest.accelerometer.z} unit="m/s2" />
            </>
          ) : (
            <p className="text-xs text-mist-600">No telemetry yet</p>
          )}
        </div>
        <div>
          <p className="mb-1 text-[10px] uppercase tracking-widest text-mist-600">
            Gyroscope (deg/s)
          </p>
          {latest ? (
            <>
              <AxisValue label="X" value={latest.gyroscope.x} unit="deg/s" />
              <AxisValue label="Y" value={latest.gyroscope.y} unit="deg/s" />
              <AxisValue label="Z" value={latest.gyroscope.z} unit="deg/s" />
            </>
          ) : (
            <p className="text-xs text-mist-600">No telemetry yet</p>
          )}
        </div>
        <div>
          <p className="mb-1 text-[10px] uppercase tracking-widest text-mist-600">
            Magnetic Field (uT)
          </p>
          {latest ? (
            <>
              <AxisValue label="X" value={latest.magneticField.x} unit="uT" />
              <AxisValue label="Y" value={latest.magneticField.y} unit="uT" />
              <AxisValue label="Z" value={latest.magneticField.z} unit="uT" />
            </>
          ) : (
            <p className="text-xs text-mist-600">No telemetry yet</p>
          )}
        </div>
      </div>

      <p className="text-[10px] leading-relaxed text-mist-600">
        Motion + magnetic telemetry is supporting physical vessel data. It is not rogue-wave or
        geomagnetic-storm detection.
      </p>
    </Card>
  )
}
