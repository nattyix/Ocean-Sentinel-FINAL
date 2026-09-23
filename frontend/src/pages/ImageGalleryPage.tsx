import { useQuery } from '@tanstack/react-query'
import { Card } from '@/components/ui/Card'
import { apiClient } from '@/lib/apiClient'
import type { OceanImage, Page } from '@/types/dataset'

/** Sprint 2 dataset-inspection page — metadata only; no CV model runs yet. */
export function ImageGalleryPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['ocean-images'],
    queryFn: () => apiClient.get<Page<OceanImage>>('/api/v1/images', { pageSize: 50 }),
  })

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Image Gallery</h1>
        <p className="text-sm text-mist-500">
          Sea-state imagery organized into train/validation/test
        </p>
      </div>

      <Card>
        {isError ? (
          <p className="py-10 text-center text-sm text-critical-400">Failed to load images.</p>
        ) : isLoading ? (
          <p className="py-10 text-center text-sm text-mist-500">Loading…</p>
        ) : !data || data.items.length === 0 ? (
          <p className="py-10 text-center text-sm text-mist-500">
            No images organized yet — run the image dataset organizer against a source directory to
            populate this gallery.
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {data.items.map((image) => (
              <div
                key={image.id}
                className="flex flex-col gap-1 rounded-lg border border-abyss-600/50 p-3 text-xs text-mist-400"
              >
                <span className="truncate font-mono text-mist-300">{image.file_path}</span>
                <span className="uppercase tracking-wide text-signal-400">{image.label}</span>
                <span>{image.split}</span>
                {image.is_augmented && <span className="text-warning-400">augmented</span>}
              </div>
            ))}
          </div>
        )}
      </Card>

      {data && (
        <p className="text-xs text-mist-500">
          Showing {data.items.length} of {data.total} total images.
        </p>
      )}
    </div>
  )
}
