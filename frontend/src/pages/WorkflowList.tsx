import { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useQuery } from '@tanstack/react-query'
import { Plus, Filter, RefreshCw, ListTodo } from 'lucide-react'
import {
  Card,
  CardContent,
  Button,
  Select,
  SkeletonWorkflowList,
} from '@/components/ui'
import { WorkflowCard } from '@/components/workflow'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { listWorkflows } from '@/api/workflows'
import type { WorkflowStatus } from '@/api/types'

export function WorkflowList() {
  const language = useLanguage()
  const t = getTranslation(language)
  const [statusFilter, setStatusFilter] = useState<string>('')

  const {
    data,
    isLoading,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ['workflows', statusFilter],
    queryFn: () => listWorkflows(statusFilter || undefined, 50),
    refetchInterval: 15000,
  })

  const statusOptions = [
    { value: '', label: t.common.all },
    { value: 'pending', label: t.status.pending },
    { value: 'researching', label: t.status.researching },
    { value: 'analyzing', label: t.status.analyzing },
    { value: 'writing', label: t.status.writing },
    { value: 'completed', label: t.status.completed },
    { value: 'failed', label: t.status.failed },
  ]

  const workflows = data?.workflows || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">{t.workflowList.title}</h1>
          <p className="text-dark-400">
            {workflows.length} {language === 'de' ? 'Workflows' : 'workflows'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => refetch()}
            loading={isFetching}
          >
            <RefreshCw className="h-4 w-4" />
          </Button>
          <Link to="/workflows/new">
            <Button icon={<Plus className="h-4 w-4" />}>
              {t.nav.newWorkflow}
            </Button>
          </Link>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="py-4">
          <div className="flex items-center gap-4">
            <Filter className="h-4 w-4 text-dark-400" />
            <Select
              options={statusOptions}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-48"
            />
          </div>
        </CardContent>
      </Card>

      {/* List */}
      {isLoading ? (
        <SkeletonWorkflowList />
      ) : workflows.length === 0 ? (
        <Card className="text-center py-16">
          <CardContent>
            <ListTodo className="h-16 w-16 mx-auto text-dark-600 mb-4" />
            <h3 className="text-lg font-medium text-dark-200 mb-2">
              {t.workflowList.noWorkflows}
            </h3>
            <p className="text-dark-500 mb-6">
              {statusFilter
                ? language === 'de'
                  ? `Keine Workflows mit Status "${t.status[statusFilter as WorkflowStatus] || statusFilter}" gefunden`
                  : `No workflows found with status "${t.status[statusFilter as WorkflowStatus] || statusFilter}"`
                : t.workflowList.createFirst}
            </p>
            <Link to="/workflows/new">
              <Button icon={<Plus className="h-4 w-4" />}>
                {t.workflow.createNew}
              </Button>
            </Link>
          </CardContent>
        </Card>
      ) : (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="space-y-3"
        >
          {workflows.map((workflow, index) => (
            <WorkflowCard
              key={workflow.workflow_id}
              workflow={workflow}
              index={index}
            />
          ))}
        </motion.div>
      )}
    </div>
  )
}
