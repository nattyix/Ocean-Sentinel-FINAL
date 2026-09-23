interface PlaceholderPageProps {
  title: string
}

/** Generic placeholder for routes not yet implemented (Sprint 2+). */
export function PlaceholderPage({ title }: PlaceholderPageProps) {
  return (
    <div className="flex flex-col gap-2">
      <h1 className="text-lg font-semibold text-white">{title}</h1>
      <p className="text-sm text-mist-500">This view is scheduled for a later sprint.</p>
    </div>
  )
}
