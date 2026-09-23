import { motion } from 'framer-motion'
import { cn } from '@/lib/cn'

interface LoadingProps {
  label?: string
  fullscreen?: boolean
  size?: 'sm' | 'md' | 'lg'
}

const sizeClass: Record<NonNullable<LoadingProps['size']>, string> = {
  sm: 'h-4 w-4 border-2',
  md: 'h-8 w-8 border-2',
  lg: 'h-12 w-12 border-[3px]',
}

/** Sonar-ping style loading indicator, consistent with the instrument-panel aesthetic. */
export function Loading({ label = 'Loading', fullscreen = false, size = 'md' }: LoadingProps) {
  const content = (
    <div className="flex flex-col items-center gap-3">
      <motion.div
        className={cn('rounded-full border-signal-500/30 border-t-signal-400', sizeClass[size])}
        animate={{ rotate: 360 }}
        transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
      />
      <span className="text-xs uppercase tracking-widest text-mist-500">{label}</span>
    </div>
  )

  if (fullscreen) {
    return (
      <div className="flex h-full w-full items-center justify-center bg-abyss-900">{content}</div>
    )
  }

  return content
}
