import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { ConfidenceBar } from '@/components/ui/ConfidenceBar'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Loading } from '@/components/ui/Loading'
import { apiClient } from '@/lib/apiClient'
import type { CVPredictionResponse } from '@/types/ai'

type ImageQuality = {
  status: 'good' | 'warning' | 'poor'
  width: number
  height: number
  blur_score: number
  brightness: number
  contrast: number
  issues: string[]
  warnings: string[]
}

type CVResult = CVPredictionResponse & {
  imageQuality: ImageQuality
  oodScore: number
  oodStatus: 'KNOWN' | 'UNCERTAIN' | 'UNKNOWN'
  oodNearestClass: string
}

function qualityStatusClass(status: ImageQuality['status']): string {
  if (status === 'good') {
    return 'border-success-500/30 bg-success-500/5 text-success-400'
  }

  if (status === 'warning') {
    return 'border-warning-500/30 bg-warning-500/5 text-warning-400'
  }

  return 'border-critical-500/30 bg-critical-500/5 text-critical-400'
}

function qualityStatusLabel(status: ImageQuality['status']): string {
  if (status === 'good') return 'Good'
  if (status === 'warning') return 'Warning'
  return 'Poor'
}

function oodStatusClass(
  status: CVResult['oodStatus'],
): string {
  if (status === 'KNOWN') {
    return 'border-success-500/30 bg-success-500/5 text-success-400'
  }

  if (status === 'UNCERTAIN') {
    return 'border-warning-500/30 bg-warning-500/5 text-warning-400'
  }

  return 'border-critical-500/30 bg-critical-500/5 text-critical-400'
}

function oodStatusLabel(
  status: CVResult['oodStatus'],
): string {
  if (status === 'KNOWN') return 'Known'
  if (status === 'UNCERTAIN') return 'Uncertain'
  return 'Unknown / OOD'
}

function formatClassName(className: string): string {
  return className
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
}

/** Sprint 3 AI testing page — for development/verification, not final UI. */
export function ComputerVisionAIPage() {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [file, setFile] = useState<File | null>(null)

  const mutation = useMutation({
    mutationFn: async (selectedFile: File) => {
      const formData = new FormData()
      formData.append('file', selectedFile)

      return apiClient.postFormData<CVResult>(
        '/api/v1/predict/cv',
        formData,
      )
    },
  })

  function handleFileChange(
    e: React.ChangeEvent<HTMLInputElement>,
  ): void {
    const selected = e.target.files?.[0]

    if (!selected) return

    setFile(selected)
    setPreviewUrl(URL.createObjectURL(selected))
    mutation.reset()
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">
          Computer Vision AI
        </h1>

        <p className="text-sm text-mist-500">
          Upload a sea-state image to test the CV Engine&apos;s
          classification
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Upload */}
        <Card>
          <p className="mb-4 text-sm font-medium text-white">
            Upload Image
          </p>

          <input
            type="file"
            accept="image/*"
            onChange={handleFileChange}
            className="w-full text-xs text-mist-400 file:mr-3 file:rounded-md file:border-0 file:bg-signal-500/10 file:px-3 file:py-2 file:text-xs file:text-signal-400"
          />

          {previewUrl && (
            <img
              src={previewUrl}
              alt="Upload preview"
              className="mt-4 w-full rounded-lg"
            />
          )}

          <button
            type="button"
            onClick={() => file && mutation.mutate(file)}
            disabled={!file || mutation.isPending}
            className="mt-4 w-full rounded-md bg-signal-500/10 py-2 text-sm font-medium text-signal-400 transition-colors hover:bg-signal-500/20 disabled:opacity-50"
          >
            {mutation.isPending
              ? 'Running inference…'
              : 'Classify Image'}
          </button>
        </Card>

        {/* Result */}
        <Card>
          <p className="mb-4 text-sm font-medium text-white">
            Result
          </p>

          {mutation.isPending && (
            <Loading label="Running model" />
          )}

          {mutation.isError && (
            <p className="text-sm text-critical-400">
              Prediction failed — model may not be trained yet. Run
              `python -m ml.cv.train`.
            </p>
          )}

          {mutation.data && (
            <div className="flex flex-col gap-5">
              {/* Prediction */}
              <div>
                <p className="mb-2 text-xs uppercase tracking-wide text-mist-500">
                  Predicted Sea State
                </p>

                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold uppercase tracking-wide text-signal-400">
                    {mutation.data.predictedClass}
                  </span>

                  {mutation.data.isPreliminary && (
                    <StatusBadge
                      passed={false}
                      label="preliminary"
                    />
                  )}
                </div>
              </div>

              {/* Image Quality */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <p className="text-xs uppercase tracking-wide text-mist-500">
                    Image Quality
                  </p>

                  <span
                    className={`rounded-full border px-2 py-1 text-[10px] font-semibold uppercase tracking-wide ${qualityStatusClass(
                      mutation.data.imageQuality.status,
                    )}`}
                  >
                    {qualityStatusLabel(
                      mutation.data.imageQuality.status,
                    )}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-md border border-abyss-600/50 bg-abyss-800/40 p-2">
                    <p className="text-[10px] uppercase tracking-wide text-mist-500">
                      Resolution
                    </p>

                    <p className="mt-1 text-xs text-white">
                      {mutation.data.imageQuality.width} ×{' '}
                      {mutation.data.imageQuality.height}
                    </p>
                  </div>

                  <div className="rounded-md border border-abyss-600/50 bg-abyss-800/40 p-2">
                    <p className="text-[10px] uppercase tracking-wide text-mist-500">
                      Blur Score
                    </p>

                    <p className="mt-1 text-xs text-white">
                      {mutation.data.imageQuality.blur_score.toFixed(1)}
                    </p>
                  </div>

                  <div className="rounded-md border border-abyss-600/50 bg-abyss-800/40 p-2">
                    <p className="text-[10px] uppercase tracking-wide text-mist-500">
                      Brightness
                    </p>

                    <p className="mt-1 text-xs text-white">
                      {mutation.data.imageQuality.brightness.toFixed(1)}
                      {' / 255'}
                    </p>
                  </div>

                  <div className="rounded-md border border-abyss-600/50 bg-abyss-800/40 p-2">
                    <p className="text-[10px] uppercase tracking-wide text-mist-500">
                      Contrast
                    </p>

                    <p className="mt-1 text-xs text-white">
                      {mutation.data.imageQuality.contrast.toFixed(1)}
                    </p>
                  </div>
                </div>

                {mutation.data.imageQuality.warnings.length > 0 && (
                  <div className="mt-3 rounded-md border border-warning-500/30 bg-warning-500/5 p-3">
                    <p className="mb-1 text-xs font-medium text-warning-400">
                      Quality warnings
                    </p>

                    <ul className="flex flex-col gap-1">
                      {mutation.data.imageQuality.warnings.map(
                        (warning) => (
                          <li
                            key={warning}
                            className="text-xs text-warning-400"
                          >
                            • {warning}
                          </li>
                        ),
                      )}
                    </ul>
                  </div>
                )}

                {mutation.data.imageQuality.issues.length > 0 && (
                  <div className="mt-3 rounded-md border border-critical-500/30 bg-critical-500/5 p-3">
                    <p className="mb-1 text-xs font-medium text-critical-400">
                      Quality issues
                    </p>

                    <ul className="flex flex-col gap-1">
                      {mutation.data.imageQuality.issues.map(
                        (issue) => (
                          <li
                            key={issue}
                            className="text-xs text-critical-400"
                          >
                            • {issue}
                          </li>
                        ),
                      )}
                    </ul>
                  </div>
                )}
              </div>

              {/* OOD Detection */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <div>
                    <p className="text-xs uppercase tracking-wide text-mist-500">
                      OOD Detection
                    </p>

                    <p className="mt-1 text-[11px] text-mist-500">
                      Feature-space check against known Beaufort classes
                    </p>
                  </div>

                  <span
                    className={`rounded-full border px-2 py-1 text-[10px] font-semibold uppercase tracking-wide ${oodStatusClass(
                      mutation.data.oodStatus,
                    )}`}
                  >
                    {oodStatusLabel(
                      mutation.data.oodStatus,
                    )}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-md border border-abyss-600/50 bg-abyss-800/40 p-2">
                    <p className="text-[10px] uppercase tracking-wide text-mist-500">
                      OOD Score
                    </p>

                    <p className="mt-1 text-xs font-semibold text-white">
                      {mutation.data.oodScore.toFixed(3)}
                    </p>
                  </div>

                  <div className="rounded-md border border-abyss-600/50 bg-abyss-800/40 p-2">
                    <p className="text-[10px] uppercase tracking-wide text-mist-500">
                      Nearest Class
                    </p>

                    <p className="mt-1 text-xs font-semibold text-white">
                      {formatClassName(
                        mutation.data.oodNearestClass,
                      )}
                    </p>
                  </div>
                </div>

                <div
                  className={`mt-3 rounded-md border p-3 ${
                    mutation.data.oodStatus === 'KNOWN'
                      ? 'border-success-500/30 bg-success-500/5'
                      : mutation.data.oodStatus === 'UNCERTAIN'
                        ? 'border-warning-500/30 bg-warning-500/5'
                        : 'border-critical-500/30 bg-critical-500/5'
                  }`}
                >
                  <p
                    className={`text-xs ${
                      mutation.data.oodStatus === 'KNOWN'
                        ? 'text-success-400'
                        : mutation.data.oodStatus === 'UNCERTAIN'
                          ? 'text-warning-400'
                          : 'text-critical-400'
                    }`}
                  >
                    <span className="font-semibold">
                      {mutation.data.oodStatus === 'KNOWN'
                        ? 'In-distribution:'
                        : mutation.data.oodStatus === 'UNCERTAIN'
                          ? 'Review recommended:'
                          : 'Potential OOD:'}
                    </span>{' '}

                    {mutation.data.oodStatus === 'KNOWN'
                      ? 'The image is within the detector’s known feature-space range.'
                      : mutation.data.oodStatus === 'UNCERTAIN'
                        ? 'The image is somewhat outside the typical known range. Treat the classification with additional caution.'
                        : 'The image is substantially outside the known feature-space range. The Beaufort classification may not be reliable for this input.'}
                  </p>
                </div>
              </div>

              {/* Grad-CAM */}
              <div>
                <p className="mb-1 text-xs uppercase tracking-wide text-mist-500">
                  Grad-CAM
                </p>

                <img
                  src={`data:image/png;base64,${mutation.data.gradcamHeatmapBase64}`}
                  alt="Grad-CAM heatmap"
                  className="w-full rounded-lg border border-abyss-600/50"
                />
              </div>

              {/* Probability Distribution */}
              <div className="flex flex-col gap-2">
                <p className="text-xs uppercase tracking-wide text-mist-500">
                  Probability Distribution
                </p>

                {Object.entries(
                  mutation.data.probabilityDistribution,
                ).map(([cls, prob]) => (
                  <ConfidenceBar
                    key={cls}
                    value={prob}
                    label={cls}
                  />
                ))}
              </div>

              {/* Metrics */}
              <div className="grid grid-cols-2 gap-3 text-xs text-mist-400">
                <span>
                  Confidence:{' '}
                  {(mutation.data.confidence * 100).toFixed(1)}%
                </span>

                <span>
                  Latency:{' '}
                  {mutation.data.processingTimeMs.toFixed(1)}ms
                </span>

                <span className="col-span-2">
                  Model version: {mutation.data.modelVersion}
                </span>
              </div>

              {mutation.data.preliminaryNote && (
                <p className="rounded-md border border-warning-500/30 bg-warning-500/5 p-2 text-xs text-warning-400">
                  {mutation.data.preliminaryNote}
                </p>
              )}
            </div>
          )}

          {!mutation.data &&
            !mutation.isPending &&
            !mutation.isError && (
              <p className="text-sm text-mist-500">
                Upload an image to run inference.
              </p>
            )}
        </Card>
      </div>
    </div>
  )
}