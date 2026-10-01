import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { SourceBadge } from '@/components/hardware/InspectionPrimitives'
import { Card } from '@/components/ui/Card'
import { useHardwareInspection } from '@/hooks/useHardwareInspection'
import { apiClient } from '@/lib/apiClient'
import type { DatasetSplit, OceanImage, Page, SeaStateLabel } from '@/types/dataset'

const splits: DatasetSplit[] = ['train', 'validation', 'test']
const classes: SeaStateLabel[] = ['calm', 'moderate', 'rough', 'severe', 'extreme']

function filename(path: string) {
  return path.split(/[\\/]/).at(-1) ?? path
}

function DistributionBar({ label, count, total }: { label: string; count: number; total: number }) {
  const percentage = total > 0 ? (count / total) * 100 : 0
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-xs">
        <span className="capitalize text-mist-300">{label}</span>
        <span className="font-mono text-mist-500">{count}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-abyss-700">
        <div
          className="h-full rounded-full bg-signal-400 transition-[width] duration-500"
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  )
}

export function ImageGalleryPage() {
  const [selectedImage, setSelectedImage] = useState<OceanImage | null>(null)
  const [showFutureCamera, setShowFutureCamera] = useState(false)
  const { statusQuery } = useHardwareInspection()
  const imageQuery = useQuery({
    queryKey: ['ocean-images', 'inspection'],
    queryFn: () => apiClient.get<Page<OceanImage>>('/api/v1/images', { pageSize: 500 }),
  })
  const statisticsQuery = useQuery({
    queryKey: ['ocean-images', 'distributions'],
    queryFn: async () => {
      const [splitPages, classPages] = await Promise.all([
        Promise.all(
          splits.map((split) =>
            apiClient.get<Page<OceanImage>>('/api/v1/images', { pageSize: 1, split }),
          ),
        ),
        Promise.all(
          classes.map((label) =>
            apiClient.get<Page<OceanImage>>('/api/v1/images', { pageSize: 1, label }),
          ),
        ),
      ])
      return {
        splits: Object.fromEntries(
          splits.map((split, index) => [split, splitPages[index]?.total ?? 0]),
        ) as Record<DatasetSplit, number>,
        classes: Object.fromEntries(
          classes.map((label, index) => [label, classPages[index]?.total ?? 0]),
        ) as Record<SeaStateLabel, number>,
      }
    },
  })
  const data = imageQuery.data
  const images = data?.items ?? []
  const total = data?.total ?? 0
  const splitCounts =
    statisticsQuery.data?.splits ??
    (Object.fromEntries(
      splits.map((split) => [split, images.filter((image) => image.split === split).length]),
    ) as Record<DatasetSplit, number>)
  const classCounts =
    statisticsQuery.data?.classes ??
    (Object.fromEntries(
      classes.map((label) => [label, images.filter((image) => image.label === label).length]),
    ) as Record<SeaStateLabel, number>)
  const dimensioned = images.filter(
    (image) => image.width_px != null && image.height_px != null,
  ).length
  const uniquePaths = new Set(images.map((image) => image.file_path)).size
  const duplicatePathRecords = images.length - uniquePaths
  const augmented = images.filter((image) => image.is_augmented).length
  const fullDatasetInspected = images.length === total
  const hardware = statusQuery.data?.lastTelemetry

  return (
    <div className="flex flex-col gap-6">
      <header className="relative overflow-hidden rounded-xl border border-signal-400/20 bg-gradient-to-br from-abyss-800 via-abyss-900 to-abyss-950 p-5 sm:p-7">
        <div className="absolute right-0 top-0 h-52 w-52 rounded-full bg-signal-400/5 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.3em] text-signal-400">
              Ocean Sentinel
            </p>
            <h1 className="text-2xl font-semibold text-white">Vision &amp; Image Intelligence</h1>
            <p className="mt-1 text-sm text-mist-400">
              Hardware visibility, dataset readiness, and computer-vision provenance
            </p>
          </div>
          <SourceBadge tone="unavailable">Camera not connected</SourceBadge>
        </div>
      </header>

      <Card className="border-warning-500/20 bg-warning-500/[0.03]">
        <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr] lg:items-center">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.24em] text-mist-500">
              Vision Hardware
            </p>
            <div className="mt-3 flex items-center gap-3">
              <span className="h-3 w-3 rounded-full border-2 border-mist-500 bg-abyss-900" />
              <h2 className="text-base font-semibold text-white">No physical camera connected</h2>
            </div>
            <p className="mt-3 max-w-2xl text-xs leading-5 text-mist-400">
              The current ESP32 telemetry system provides motion and magnetic-field data. No
              physical camera source is connected, and no live camera stream is generated.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {[
              ['ESP32', statusQuery.data?.online === true],
              ['MPU6050', hardware?.sensorStatus.mpu6050 === 'ok'],
              ['QMC5883L', hardware?.sensorStatus.magnetometer === 'ok'],
              ['Camera', false],
            ].map(([label, connected]) => (
              <div
                key={String(label)}
                className="flex items-center justify-between rounded border border-abyss-700/60 bg-abyss-900/50 p-3 text-xs"
              >
                <span className="text-mist-300">{label}</span>
                <span className={connected ? 'text-signal-400' : 'text-mist-600'}>
                  {connected ? 'CONNECTED' : 'NOT CONNECTED'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </Card>

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <p className="text-sm font-medium text-white">Vision Dataset</p>
              <SourceBadge tone="derived">Software dataset</SourceBadge>
            </div>
            <p className="mt-1 text-xs text-mist-500">
              Database-indexed image metadata, separate from physical hardware
            </p>
          </div>
          <span
            className={`rounded-full border px-3 py-1 text-[10px] font-semibold tracking-widest ${total > 0 ? 'border-signal-400/30 bg-signal-400/10 text-signal-400' : 'border-mist-600/50 bg-abyss-800 text-mist-500'}`}
          >
            {total > 0 ? 'AVAILABLE' : 'EMPTY'}
          </span>
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {splits.map((split) => (
            <div key={split} className="rounded-lg border border-abyss-700/50 bg-abyss-900/40 p-4">
              <p className="text-[9px] uppercase tracking-widest text-mist-600">{split}</p>
              <p className="mt-2 font-mono text-2xl font-semibold text-white">
                {splitCounts[split]}
              </p>
            </div>
          ))}
          <div className="rounded-lg border border-signal-400/20 bg-signal-400/[0.03] p-4">
            <p className="text-[9px] uppercase tracking-widest text-signal-400">Total indexed</p>
            <p className="mt-2 font-mono text-2xl font-semibold text-white">{total}</p>
          </div>
        </div>
        <p className="mt-3 text-[10px] text-mist-600">
          Configured metadata classes: calm, moderate, rough, severe, and extreme. With no indexed
          records, no class is claimed to be present.
        </p>
      </Card>

      <div className="grid gap-6 xl:grid-cols-[1.2fr_1fr]">
        <Card>
          <div className="mb-5 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Class Distribution</p>
              <p className="text-xs text-mist-500">Counts from indexed API records</p>
            </div>
            <SourceBadge tone="derived">Metadata</SourceBadge>
          </div>
          <div className="space-y-4">
            {classes.map((label) => (
              <DistributionBar key={label} label={label} count={classCounts[label]} total={total} />
            ))}
          </div>
          {total === 0 && (
            <p className="mt-5 rounded border border-dashed border-abyss-600/70 bg-abyss-900/40 p-4 text-center text-xs text-mist-500">
              No operational dataset records are available to plot.
            </p>
          )}
        </Card>

        <Card>
          <div className="mb-5 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">Dataset Quality</p>
              <p className="text-xs text-mist-500">Known evidence and explicit unknowns</p>
            </div>
            <SourceBadge tone="derived">Observed</SourceBadge>
          </div>
          {[
            ['Indexed records', total.toString(), true],
            [
              'Metadata inspected',
              `${images.length}${fullDatasetInspected ? '' : ` of ${total}`}`,
              true,
            ],
            ['Dimensions recorded', dimensioned.toString(), true],
            ['Augmented records', augmented.toString(), true],
            [
              'Duplicate database paths',
              fullDatasetInspected ? duplicatePathRecords.toString() : 'Partial inspection',
              fullDatasetInspected,
            ],
            ['Filesystem files scanned', 'Unavailable', false],
            ['Decode-valid images', 'Unavailable', false],
            ['Missing / invalid files', 'Unavailable', false],
            ['Content duplicates', 'Unavailable', false],
          ].map(([label, value, known]) => (
            <div
              key={String(label)}
              className="flex items-center justify-between border-b border-abyss-700/40 py-2.5 text-xs"
            >
              <span className="text-mist-400">{label}</span>
              <span className={known ? 'font-mono text-white' : 'text-mist-600'}>{value}</span>
            </div>
          ))}
          <p className="mt-3 text-[10px] leading-4 text-mist-600">
            File existence, decoding, and hash-based duplicates require a backend filesystem audit;
            database row counts are not presented as file-validation results.
          </p>
        </Card>
      </div>

      <Card>
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-white">Indexed Image Gallery</p>
            <p className="text-xs text-mist-500">
              Software records only; no physical vessel captures
            </p>
          </div>
          <SourceBadge tone="derived">Software</SourceBadge>
        </div>
        {imageQuery.isError ? (
          <p className="py-12 text-center text-sm text-critical-400">
            Failed to load image records.
          </p>
        ) : imageQuery.isLoading ? (
          <p className="py-12 text-center text-sm text-mist-500">Loading image metadata...</p>
        ) : images.length === 0 ? (
          <div className="flex min-h-64 flex-col items-center justify-center rounded-xl border border-dashed border-abyss-600/70 bg-abyss-900/30 px-6 text-center">
            <div className="mb-4 grid h-16 w-20 place-items-center rounded-lg border border-abyss-600 bg-abyss-800/70">
              <svg
                viewBox="0 0 32 32"
                className="h-8 w-8 text-mist-600"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                aria-hidden="true"
              >
                <rect x="3" y="5" width="26" height="22" rx="2" />
                <circle cx="11" cy="12" r="2.5" />
                <path d="m5 24 7-7 5 5 3-3 7 5" />
              </svg>
            </div>
            <p className="text-sm font-medium text-white">Operational vision dataset is empty</p>
            <p className="mt-2 max-w-lg text-xs leading-5 text-mist-500">
              No image metadata is indexed in the live database and no production image dataset is
              installed. Test fixtures are intentionally excluded from this operational gallery.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {images.map((image) => (
              <button
                key={image.id}
                type="button"
                onClick={() => setSelectedImage(image)}
                className="group overflow-hidden rounded-xl border border-abyss-700/60 bg-abyss-900/40 text-left transition hover:border-signal-400/30 hover:bg-abyss-800/60"
              >
                <div className="grid aspect-video place-items-center border-b border-abyss-700/50 bg-[radial-gradient(circle_at_center,rgba(94,234,212,.06),transparent_65%)]">
                  <div className="text-center">
                    <p className="text-[10px] uppercase tracking-widest text-mist-600">
                      Preview unavailable
                    </p>
                    <p className="mt-1 text-[9px] text-mist-600">No image-serving endpoint</p>
                  </div>
                </div>
                <div className="p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate font-mono text-xs text-mist-200">
                      {filename(image.file_path)}
                    </p>
                    <span className="text-[9px] uppercase text-signal-400">{image.label}</span>
                  </div>
                  <div className="mt-2 flex justify-between text-[10px] text-mist-500">
                    <span className="uppercase">{image.split}</span>
                    <span>
                      {image.width_px && image.height_px
                        ? `${image.width_px} x ${image.height_px}`
                        : 'dimensions unknown'}
                    </span>
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}
      </Card>

      <Card>
        <div className="grid gap-4 md:grid-cols-[1fr_auto_1fr_auto_1fr] md:items-center">
          <div className="rounded-lg border border-abyss-700/50 bg-abyss-900/50 p-4 text-center">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Input</p>
            <p className="mt-2 text-sm text-white">Image Dataset</p>
            <p className="mt-1 text-[10px] text-mist-500">0 indexed records</p>
          </div>
          <span className="hidden text-abyss-500 md:block">&gt;</span>
          <div className="rounded-lg border border-abyss-700/50 bg-abyss-900/50 p-4 text-center">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Inference</p>
            <p className="mt-2 text-sm text-white">CV Model</p>
            <p className="mt-1 text-[10px] text-warning-400">No deployed artifact</p>
          </div>
          <span className="hidden text-abyss-500 md:block">&gt;</span>
          <div className="rounded-lg border border-abyss-700/50 bg-abyss-900/50 p-4 text-center">
            <p className="text-[9px] uppercase tracking-widest text-mist-600">Analysis</p>
            <p className="mt-2 text-sm text-white">Model Insights</p>
            <Link
              to="/ai/cv"
              className="mt-1 inline-block text-[10px] text-signal-400 hover:text-signal-300"
            >
              Open CV workspace
            </Link>
          </div>
        </div>
        <p className="mt-4 text-[10px] leading-4 text-mist-600">
          The repository contains a CV training pipeline and synthetic test fixtures, but no
          production image dataset or deployed CV model artifact. No inference readiness is claimed.
        </p>
      </Card>

      <Card>
        <button
          type="button"
          onClick={() => setShowFutureCamera((value) => !value)}
          className="flex w-full items-center justify-between text-left"
        >
          <div>
            <div className="flex items-center gap-2">
              <p className="text-sm font-medium text-white">Future Hardware Camera</p>
              <SourceBadge tone="unavailable">Not connected</SourceBadge>
            </div>
            <p className="mt-1 text-xs text-mist-500">
              Architecture boundary only; no streaming implementation
            </p>
          </div>
          <span className="text-xl text-mist-500">{showFutureCamera ? '-' : '+'}</span>
        </button>
        {showFutureCamera && (
          <div className="mt-5 border-t border-abyss-700/50 pt-5">
            <div className="grid gap-2 sm:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr_auto_1fr] sm:items-center">
              {['Camera', 'ESP32', 'Wi-Fi', 'Backend', 'Image Gallery'].map((label, index) => (
                <div key={label} className="contents">
                  <div className="rounded border border-dashed border-abyss-600/70 bg-abyss-900/30 p-3 text-center text-xs text-mist-400">
                    {label}
                  </div>
                  {index < 4 && <span className="hidden text-abyss-500 sm:block">&gt;</span>}
                </div>
              ))}
            </div>
            <p className="mt-4 text-xs text-mist-500">
              This path describes a possible future integration. It does not represent connected
              hardware, captured images, or an active stream.
            </p>
          </div>
        )}
      </Card>

      <div className="flex flex-wrap gap-4 rounded-lg border border-abyss-700/50 bg-abyss-900/40 px-4 py-3 text-[10px] text-mist-500">
        <span>
          <SourceBadge>Real hardware</SourceBadge> ESP32, MPU6050, QMC5883L
        </span>
        <span>
          <SourceBadge tone="derived">Software dataset</SourceBadge> indexed metadata
        </span>
        <span>
          <SourceBadge tone="unavailable">Not connected</SourceBadge> physical camera
        </span>
      </div>

      {selectedImage && (
        <div
          className="fixed inset-0 z-50 grid place-items-center bg-abyss-950/85 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label="Image metadata"
        >
          <div className="w-full max-w-xl rounded-xl border border-abyss-600 bg-abyss-900 p-5 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-[10px] uppercase tracking-widest text-mist-500">
                  Software image record
                </p>
                <h2 className="mt-1 font-mono text-sm text-white">
                  {filename(selectedImage.file_path)}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setSelectedImage(null)}
                className="rounded border border-abyss-600 px-2 py-1 text-xs text-mist-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <div className="my-5 grid aspect-video place-items-center rounded-lg border border-dashed border-abyss-600 bg-abyss-950/50 text-center">
              <div>
                <p className="text-xs text-mist-400">Image preview unavailable</p>
                <p className="mt-1 text-[10px] text-mist-600">
                  The backend does not expose image bytes.
                </p>
              </div>
            </div>
            {[
              ['Class', selectedImage.label],
              ['Split', selectedImage.split],
              ['Source', selectedImage.source],
              [
                'Dimensions',
                selectedImage.width_px && selectedImage.height_px
                  ? `${selectedImage.width_px} x ${selectedImage.height_px}`
                  : 'Unknown',
              ],
              ['Captured', new Date(selectedImage.captured_at).toLocaleString()],
              ['Augmented', selectedImage.is_augmented ? 'Yes' : 'No'],
              ['Stored path', selectedImage.file_path],
            ].map(([label, value]) => (
              <div key={label} className="flex gap-4 border-b border-abyss-700/40 py-2 text-xs">
                <span className="w-24 shrink-0 text-mist-500">{label}</span>
                <span className="min-w-0 break-all font-mono text-mist-200">{value}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
