import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { StatusBadge } from '@/components/ui/StatusBadge'
import { Sparkline } from '@/components/ui/Sparkline'
import { apiClient } from '@/lib/apiClient'
import type { EngineInsight, ModelInsights } from '@/types/ai'

const ENGINE_LABELS: Record<keyof ModelInsights, string> = {
  wave: 'Wave Intelligence Engine',
  geomagnetic: 'Geomagnetic Intelligence Engine',
  communication: 'Communication Intelligence Engine',
  cv: 'Computer Vision Engine',
}

const ENGINE_SHORT_LABELS: Record<keyof ModelInsights, string> = {
  wave: 'Wave AI',
  geomagnetic: 'Geomagnetic AI',
  communication: 'Communication AI',
  cv: 'Computer Vision AI',
}

function formatPercent(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '—'
  return `${(value * 100).toFixed(1)}%`
}

function Metric({
  label,
  value,
}: {
  label: string
  value: string
}) {
  return (
    <div className="rounded-md border border-white/5 bg-white/[0.02] p-3">
      <p className="text-[10px] uppercase tracking-wide text-mist-500">
        {label}
      </p>
      <p className="mt-1 text-sm font-semibold text-white">{value}</p>
    </div>
  )
}

function ComparisonTable({ insight }: { insight: EngineInsight }) {
  const comparison = insight.report?.model_comparison

  if (!comparison) return null

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-xs">
        <thead>
          <tr className="border-b border-white/5 text-mist-500">
            <th className="py-2 pr-3">Model</th>
            <th className="py-2 pr-3 text-right">Precision</th>
            <th className="py-2 pr-3 text-right">Recall</th>
            <th className="py-2 pr-3 text-right">F1</th>
            <th className="py-2 text-right">ROC-AUC</th>
          </tr>
        </thead>

        <tbody>
          {Object.entries(comparison).map(([name, metrics]) => {
            const isBest = name === insight.report?.best_model

            return (
              <tr
                key={name}
                className={`border-b border-white/[0.03] ${
                  isBest
                    ? 'font-medium text-signal-400'
                    : 'text-mist-400'
                }`}
              >
                <td className="py-2 pr-3">
                  {name}
                  {isBest && ' ✓'}
                </td>

                <td className="py-2 pr-3 text-right">
                  {formatPercent(metrics.precision)}
                </td>

                <td className="py-2 pr-3 text-right">
                  {formatPercent(metrics.recall)}
                </td>

                <td className="py-2 pr-3 text-right">
                  {formatPercent(metrics.f1)}
                </td>

                <td className="py-2 text-right">
                  {formatPercent(metrics.roc_auc)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function ConfusionMatrix({
  matrix,
  classNames,
}: {
  matrix: number[][]
  classNames: string[]
}) {
  return (
    <div className="overflow-x-auto">
      <table className="text-xs">
        <thead>
          <tr>
            <th className="p-2"></th>

            {classNames.map((className) => (
              <th
                key={className}
                className="p-2 text-mist-500"
              >
                {className}
              </th>
            ))}
          </tr>
        </thead>

        <tbody>
          {matrix.map((row, rowIndex) => (
            <tr key={classNames[rowIndex]}>
              <td className="p-2 text-mist-500">
                {classNames[rowIndex]}
              </td>

              {row.map((cell, columnIndex) => (
                <td
                  key={columnIndex}
                  className={`min-w-12 p-2 text-center ${
                    rowIndex === columnIndex
                      ? 'bg-signal-500/10 font-medium text-signal-400'
                      : 'text-mist-400'
                  }`}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function EngineCard({
  engineKey,
  insight,
}: {
  engineKey: keyof ModelInsights
  insight: EngineInsight
}) {
  if (!insight.trained) {
    return (
      <Card>
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-white">
              {ENGINE_LABELS[engineKey]}
            </p>

            <p className="mt-1 text-xs text-mist-500">
              {ENGINE_SHORT_LABELS[engineKey]}
            </p>
          </div>

          <StatusBadge
            passed={false}
            label="not trained"
          />
        </div>

        <p className="mt-4 text-xs text-mist-500">
          No trained model is currently registered for this engine.
        </p>
      </Card>
    )
  }

  const report = insight.report
  const testMetrics = report?.test_metrics

  return (
    <Card>
      {/* Engine header */}
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-white">
            {ENGINE_LABELS[engineKey]}
          </p>

          <p className="mt-1 text-xs text-mist-500">
            {ENGINE_SHORT_LABELS[engineKey]}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <StatusBadge
            passed={true}
            label="deployed"
          />

          {insight.is_preliminary && (
            <StatusBadge
              passed={false}
              label="preliminary"
            />
          )}
        </div>
      </div>

      {/* Model metadata */}
      <div className="mb-4 grid grid-cols-1 gap-2 rounded-md border border-white/5 bg-white/[0.02] p-3 text-xs sm:grid-cols-2">
        <div>
          <p className="text-mist-500">Model</p>

          <p className="mt-1 text-mist-200">
            {insight.model_class}
          </p>
        </div>

        <div>
          <p className="text-mist-500">Registered Version</p>

          <p className="mt-1 font-mono text-mist-200">
            {insight.version}
          </p>
        </div>

        <div className="sm:col-span-2">
          <p className="text-mist-500">Trained At</p>

          <p className="mt-1 text-mist-200">
            {insight.trained_at}
          </p>
        </div>
      </div>

      {/* Ground truth */}
      {report?.ground_truth_method && (
        <div className="mb-4 rounded-md border border-white/5 bg-white/[0.02] p-3">
          <p className="text-[10px] uppercase tracking-wide text-mist-500">
            Ground Truth
          </p>

          <p className="mt-1 text-xs leading-relaxed text-mist-300">
            {report.ground_truth_method}
          </p>
        </div>
      )}

      {/* Frozen test metrics */}
      {testMetrics && (
        <div className="mb-5">
          <p className="mb-2 text-xs uppercase tracking-wide text-mist-500">
            Frozen Test Performance
          </p>

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {testMetrics.accuracy != null && (
              <Metric
                label="Accuracy"
                value={formatPercent(testMetrics.accuracy)}
              />
            )}

            {testMetrics.precision_macro != null && (
              <Metric
                label="Precision"
                value={formatPercent(
                  testMetrics.precision_macro,
                )}
              />
            )}

            {testMetrics.recall_macro != null && (
              <Metric
                label="Recall"
                value={formatPercent(
                  testMetrics.recall_macro,
                )}
              />
            )}

            {testMetrics.f1_macro != null && (
              <Metric
                label="Macro F1"
                value={formatPercent(
                  testMetrics.f1_macro,
                )}
              />
            )}

            {testMetrics.roc_auc_macro != null && (
              <Metric
                label="ROC-AUC"
                value={formatPercent(
                  testMetrics.roc_auc_macro,
                )}
              />
            )}
          </div>
        </div>
      )}

      {/* Model comparison */}
      {report?.model_comparison && (
        <div className="mb-5">
          <p className="mb-2 text-xs uppercase tracking-wide text-mist-500">
            Model Comparison
          </p>

          <ComparisonTable insight={insight} />
        </div>
      )}

      {/* Training curves */}
      <div className="grid grid-cols-1 gap-4">
        {report?.train_loss_curve && (
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-mist-500">
              Training Loss
            </p>

            <Sparkline
              values={report.train_loss_curve}
              color="var(--color-critical-400)"
            />
          </div>
        )}

        {report?.val_accuracy_curve && (
          <div>
            <p className="mb-1 text-xs uppercase tracking-wide text-mist-500">
              Validation Accuracy
            </p>

            <Sparkline
              values={report.val_accuracy_curve}
              color="var(--color-signal-400)"
            />
          </div>
        )}
      </div>

      {/* Confusion matrix */}
      {report?.confusion_matrix && report.class_names && (
        <div className="mt-5">
          <p className="mb-2 text-xs uppercase tracking-wide text-mist-500">
            Confusion Matrix
          </p>

          <ConfusionMatrix
            matrix={report.confusion_matrix}
            classNames={report.class_names}
          />
        </div>
      )}

      {/* Preliminary note */}
      {insight.preliminary_note && (
        <p className="mt-4 rounded-md border border-warning-500/30 bg-warning-500/5 p-3 text-xs leading-relaxed text-warning-400">
          {insight.preliminary_note}
        </p>
      )}
    </Card>
  )
}

export function AIPerformanceDashboardPage() {
  const {
    data,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['model-insights'],
    queryFn: () =>
      apiClient.get<ModelInsights>(
        '/api/v1/model-insights',
      ),
  })

  const engineKeys = Object.keys(
    ENGINE_LABELS,
  ) as (keyof ModelInsights)[]

  const trainedCount = data
    ? engineKeys.filter(
        (key) => data[key]?.trained,
      ).length
    : 0

  const preliminaryCount = data
    ? engineKeys.filter(
        (key) => data[key]?.is_preliminary,
      ).length
    : 0

  return (
    <div className="flex flex-col gap-6">
      {/* Page header */}
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-lg font-semibold text-white">
            AI Performance Dashboard
          </h1>

          <StatusBadge
            passed={!isError}
            label={isError ? 'error' : 'live'}
          />
        </div>

        <p className="mt-1 text-sm text-mist-500">
          Evaluation, deployment status, and model governance
          across all AI engines
        </p>
      </div>

      {/* Summary */}
      {data && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <p className="text-[10px] uppercase tracking-wide text-mist-500">
              AI Engines
            </p>

            <p className="mt-1 text-2xl font-semibold text-white">
              {engineKeys.length}
            </p>

            <p className="mt-1 text-xs text-mist-500">
              Registered engine slots
            </p>
          </Card>

          <Card>
            <p className="text-[10px] uppercase tracking-wide text-mist-500">
              Trained
            </p>

            <p className="mt-1 text-2xl font-semibold text-white">
              {trainedCount}/{engineKeys.length}
            </p>

            <p className="mt-1 text-xs text-mist-500">
              Models currently available
            </p>
          </Card>

          <Card>
            <p className="text-[10px] uppercase tracking-wide text-mist-500">
              Deployment
            </p>

            <p className="mt-1 text-2xl font-semibold text-signal-400">
              {trainedCount}
            </p>

            <p className="mt-1 text-xs text-mist-500">
              Explicitly registered latest models
            </p>
          </Card>

          <Card>
            <p className="text-[10px] uppercase tracking-wide text-mist-500">
              Preliminary
            </p>

            <p className="mt-1 text-2xl font-semibold text-white">
              {preliminaryCount}
            </p>

            <p className="mt-1 text-xs text-mist-500">
              Models flagged preliminary
            </p>
          </Card>
        </div>
      )}

      {/* Loading */}
      {isLoading && (
        <p className="text-sm text-mist-500">
          Loading model insights…
        </p>
      )}

      {/* Error */}
      {isError && (
        <Card>
          <p className="text-sm font-medium text-critical-400">
            Failed to load model insights.
          </p>

          <p className="mt-1 text-xs text-mist-500">
            Check that the backend is running and the model
            registry is accessible.
          </p>
        </Card>
      )}

      {/* Engine cards */}
      {data && (
        <div>
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-white">
              Engine Evaluation
            </h2>

            <p className="mt-1 text-xs text-mist-500">
              Metrics are read directly from the registered model
              training reports. The test set is presented as frozen
              evaluation data.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {engineKeys.map((key) => (
              <EngineCard
                key={key}
                engineKey={key}
                insight={data[key]}
              />
            ))}
          </div>
        </div>
      )}

      {/* Governance */}
      {data && (
        <Card>
          <p className="text-xs font-medium uppercase tracking-wide text-mist-500">
            Model Registry Governance
          </p>

          <div className="mt-3 grid grid-cols-1 gap-3 text-xs text-mist-400 md:grid-cols-3">
            <div>
              <p className="text-mist-200">
                Explicit deployment pointer
              </p>

              <p className="mt-1">
                The API serves the version recorded by each
                engine&apos;s latest registry pointer.
              </p>
            </div>

            <div>
              <p className="text-mist-200">
                Validation-based selection
              </p>

              <p className="mt-1">
                Model-selection information is displayed from
                the stored training reports.
              </p>
            </div>

            <div>
              <p className="text-mist-200">
                Reproducibility
              </p>

              <p className="mt-1">
                Historical model artifacts remain available
                without silently replacing the deployed version.
              </p>
            </div>
          </div>
        </Card>
      )}
    </div>
  )
}