import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight, Clock } from 'lucide-react'
import { Card, StatusBadge, Progress, Button } from '@/components/ui'
import { useLanguage } from '@/store/useAppStore'
import { formatDate, truncateText } from '@/lib/utils'
import type { WorkflowListItem } from '@/api/types'

interface WorkflowCardProps {
  workflow: WorkflowListItem
  index?: number
}

export function WorkflowCard({ workflow, index = 0 }: WorkflowCardProps) {
  const language = useLanguage()

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.1 }}
    >
      <Card hover className="group">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-2">
              <StatusBadge status={workflow.status} />
              <span className="text-xs text-dark-500">
                {workflow.workflow_id.slice(0, 8)}
              </span>
            </div>
            <h3 className="font-medium text-dark-100 truncate mb-1">
              {truncateText(workflow.topic, 60)}
            </h3>
            <div className="flex items-center gap-4 text-xs text-dark-500">
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {formatDate(workflow.created_at, language === 'de' ? 'de-DE' : 'en-US')}
              </span>
            </div>
          </div>
          <Link to={`/workflows/${workflow.workflow_id}`}>
            <Button
              variant="ghost"
              size="sm"
              className="opacity-0 group-hover:opacity-100 transition-opacity"
            >
              <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>

        {/* Progress bar for running workflows */}
        {!['completed', 'failed', 'cancelled', 'pending'].includes(workflow.status) && (
          <div className="mt-4">
            <Progress value={workflow.progress_percent} size="sm" />
          </div>
        )}
      </Card>
    </motion.div>
  )
}
