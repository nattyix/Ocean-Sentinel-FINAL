import type { ReactNode } from 'react'
import { Loading } from '@/components/ui/Loading'

export interface DataTableColumn<T> {
  header: string
  accessor: (row: T) => ReactNode
  align?: 'left' | 'right'
}

interface DataTableProps<T> {
  columns: DataTableColumn<T>[]
  rows: T[]
  isLoading?: boolean
  emptyLabel?: string
  rowKey: (row: T) => string | number
}

/** Minimal, dense table for dataset-inspection pages — verification, not final polish. */
export function DataTable<T>({
  columns,
  rows,
  isLoading,
  emptyLabel = 'No records',
  rowKey,
}: DataTableProps<T>) {
  if (isLoading) {
    return (
      <div className="flex justify-center py-10">
        <Loading label="Loading data" />
      </div>
    )
  }

  if (rows.length === 0) {
    return <p className="py-10 text-center text-sm text-mist-500">{emptyLabel}</p>
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-abyss-600/60 text-xs uppercase tracking-wider text-mist-500">
            {columns.map((col) => (
              <th
                key={col.header}
                className={col.align === 'right' ? 'py-2 pr-4 text-right' : 'py-2 pr-4'}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)} className="border-b border-abyss-700/40 text-mist-300">
              {columns.map((col) => (
                <td
                  key={col.header}
                  className={col.align === 'right' ? 'py-2 pr-4 text-right' : 'py-2 pr-4'}
                >
                  {col.accessor(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
