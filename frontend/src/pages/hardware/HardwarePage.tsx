import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { HardwareAlertPanel } from '@/components/hardware/HardwareAlertPanel'
import { HardwareDemoPanel } from '@/components/hardware/HardwareDemoPanel'
import { HMC5883LCompass } from '@/components/hardware/HMC5883LCompass'
import { MPU6050Vessel } from '@/components/hardware/MPU6050Vessel'
import { HardwareTelemetryPanel } from '@/components/hardware/HardwareTelemetryPanel'
import { apiClient } from '@/lib/apiClient'
import {
  HARDWARE_DEVICE_ID,
  type CommandOut,
  type HardwareStatus,
  type TelemetryOut,
} from '@/types/hardware'

export function HardwarePage() {
  const statusQuery = useQuery({
    queryKey: ['hardware', 'status'],
    queryFn: () =>
      apiClient.get<HardwareStatus>('/api/v1/hardware/status', { device_id: HARDWARE_DEVICE_ID }),
    refetchInterval: 2_000,
  })

  const telemetryQuery = useQuery({
    queryKey: ['hardware', 'telemetry'],
    queryFn: () =>
      apiClient.get<TelemetryOut[]>('/api/v1/hardware/telemetry', {
        device_id: HARDWARE_DEVICE_ID,
        limit: 10,
      }),
    refetchInterval: 4_000,
  })

  const commandQuery = useQuery({
    queryKey: ['hardware', 'commands'],
    queryFn: () =>
      apiClient.get<CommandOut[]>('/api/v1/hardware/commands', {
        device_id: HARDWARE_DEVICE_ID,
        limit: 10,
      }),
    refetchInterval: 5_000,
  })

  return (
    <div className="flex min-h-full flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-widest text-mist-500">
            Sprint 6 - Physical Vessel Prototype
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-white">Vessel Telemetry</h1>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <HardwareTelemetryPanel
          status={statusQuery.data}
          telemetry={telemetryQuery.data}
          isLoading={statusQuery.isLoading}
        />
        <HardwareAlertPanel
          currentCommand={statusQuery.data?.currentCommand ?? undefined}
          history={commandQuery.data}
          isLoading={statusQuery.isLoading}
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card className="flex flex-col gap-3">
          <div>
            <p className="text-sm font-medium text-white">MPU6050 — Vessel Movement</p>
            <p className="mt-1 text-xs text-mist-500">
              Live vessel tilt, acceleration and rotation from the physical sensor.
            </p>
          </div>
          <MPU6050Vessel
            accelerometer={telemetryQuery.data?.[0]?.accelerometer ?? null}
            gyroscope={telemetryQuery.data?.[0]?.gyroscope ?? null}
          />
        </Card>

        <Card className="flex flex-col gap-3">
          <div>
            <p className="text-sm font-medium text-white">
              HMC5883L — Compass / Magnetic Field
            </p>
            <p className="mt-1 text-xs text-mist-500">
              Live vessel heading from the physical compass sensor.
            </p>
          </div>
          <HMC5883LCompass
            magneticField={telemetryQuery.data?.[0]?.magneticField ?? null}
          />
        </Card>
      </div>

      <HardwareDemoPanel />
    </div>
  )
}
