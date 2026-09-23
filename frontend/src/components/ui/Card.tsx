import type { ReactNode } from 'react'
import { motion, type HTMLMotionProps } from 'framer-motion'
import { cn } from '@/lib/cn'

interface CardProps extends Omit<HTMLMotionProps<'div'>, 'children'> {
  children: ReactNode
  padded?: boolean
}

/**
 * Base glass panel used throughout the dashboard. Composition root for
 * MetricCard, Alert, and any other bordered surface.
 */
export function Card({ children, padded = true, className, ...rest }: CardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      className={cn('glass-panel rounded-xl shadow-lg shadow-black/20', padded && 'p-5', className)}
      {...rest}
    >
      {children}
    </motion.div>
  )
}
