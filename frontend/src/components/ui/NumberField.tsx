interface NumberFieldProps {
  label: string
  value: number
  onChange: (value: number) => void
  step?: number
}

/** Labeled numeric input used across the Sprint 3 AI testing pages. */
export function NumberField({ label, value, onChange, step = 0.1 }: NumberFieldProps) {
  return (
    <label className="flex flex-col gap-1 text-xs text-mist-400">
      {label}
      <input
        type="number"
        value={value}
        step={step}
        onChange={(e) => onChange(Number(e.target.value))}
        className="rounded-md border border-abyss-600/60 bg-abyss-800 px-3 py-2 text-sm text-white outline-none focus:border-signal-500/60"
      />
    </label>
  )
}
