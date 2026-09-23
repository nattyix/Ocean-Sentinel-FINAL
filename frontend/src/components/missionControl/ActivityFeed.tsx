import { AnimatePresence, motion } from 'framer-motion'
import { Card } from '@/components/ui/Card'
import type { ActivityEntry } from '@/lib/activityFeed'

interface ActivityFeedProps {
  entries: ActivityEntry[]
}

/**
 * Live activity log — every line here is a real event, not narrated fiction.
 * Deliberately does NOT simulate a fake sequential "Wave AI thinking...
 * CV analyzing..." animation implying independent real-time model calls
 * that didn't happen (the fusion engine evaluates all available modules in
 * one request, not a staged sequence) — each entry is built from the real
 * FusionResult.moduleDetails / reasoning the API actually returned (see
 * lib/activityFeed.ts). See also docs/mission-control.md.
 */
export function ActivityFeed({ entries }: ActivityFeedProps) {
  return (
    <Card>
      <p className="mb-3 text-sm font-medium text-white">AI Activity Feed</p>
      <div className="flex max-h-56 flex-col gap-1.5 overflow-y-auto">
        <AnimatePresence initial={false}>
          {entries.length === 0 && (
            <p className="text-xs text-mist-500">No activity yet — trigger a scenario.</p>
          )}
          {entries.map((entry) => (
            <motion.div
              key={entry.id}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.25 }}
              className="flex gap-2 text-xs"
            >
              <span className="shrink-0 text-mist-600">{entry.timestamp}</span>
              <span className="text-mist-300">{entry.message}</span>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </Card>
  )
}
