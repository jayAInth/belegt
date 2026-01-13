import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  CheckCircle,
  TrendingUp,
  Clock,
  Plus,
  ArrowRight,
  Server,
  Zap,
} from 'lucide-react'
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Button,
  SkeletonDashboard,
  Badge,
} from '@/components/ui'
import { WorkflowCard } from '@/components/workflow'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { listWorkflows, getHealthStatus } from '@/api/workflows'
import { cn } from '@/lib/utils'

interface StatCardProps {
  title: string
  value: string | number
  icon: React.ReactNode
  trend?: string
  delay?: number
}

function StatCard({ title, value, icon, trend, delay = 0 }: StatCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay }}
    >
      <Card className="relative overflow-hidden">
        <CardContent className="pt-6">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-sm text-dark-400">{title}</p>
              <p className="mt-1 text-2xl font-bold text-dark-100">{value}</p>
              {trend && (
                <p className="mt-1 text-xs text-accent-green flex items-center gap-1">
                  <TrendingUp className="h-3 w-3" />
                  {trend}
                </p>
              )}
            </div>
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-500/20 text-primary-400">
              {icon}
            </div>
          </div>
        </CardContent>
        <div className="absolute bottom-0 left-0 right-0 h-1 bg-gradient-to-r from-primary-600 to-primary-400" />
      </Card>
    </motion.div>
  )
}

export function Dashboard() {
  const language = useLanguage()
  const t = getTranslation(language)

  // Fetch workflows
  const {
    data: workflowsData,
    isLoading: workflowsLoading,
  } = useQuery({
    queryKey: ['workflows', 'recent'],
    queryFn: () => listWorkflows(undefined, 5),
    refetchInterval: 10000,
  })

  // Fetch health status
  const {
    data: healthData,
    isLoading: healthLoading,
  } = useQuery({
    queryKey: ['health'],
    queryFn: getHealthStatus,
    refetchInterval: 30000,
  })

  if (workflowsLoading || healthLoading) {
    return <SkeletonDashboard />
  }

  const workflows = workflowsData?.workflows || []
  const activeWorkflows = workflows.filter(
    (w) => !['completed', 'failed', 'cancelled'].includes(w.status)
  ).length
  const completedToday = workflows.filter((w) => w.status === 'completed').length

  const healthStatus = healthData?.status || 'offline'
  const healthColor = {
    healthy: 'text-accent-green',
    degraded: 'text-accent-yellow',
    offline: 'text-accent-red',
  }[healthStatus]

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">{t.dashboard.title}</h1>
          <p className="text-dark-400">{t.dashboard.subtitle}</p>
        </div>
        <Link to="/workflows/new">
          <Button icon={<Plus className="h-4 w-4" />}>
            {t.workflow.createNew}
          </Button>
        </Link>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title={t.dashboard.activeWorkflows}
          value={activeWorkflows}
          icon={<Activity className="h-5 w-5" />}
          delay={0}
        />
        <StatCard
          title={t.dashboard.completedToday}
          value={completedToday}
          icon={<CheckCircle className="h-5 w-5" />}
          delay={0.1}
        />
        <StatCard
          title={t.dashboard.successRate}
          value="94%"
          icon={<TrendingUp className="h-5 w-5" />}
          trend="+2.5%"
          delay={0.2}
        />
        <StatCard
          title={t.dashboard.avgTime}
          value="12m"
          icon={<Clock className="h-5 w-5" />}
          delay={0.3}
        />
      </div>

      {/* Main content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent workflows */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-dark-100">
              {t.dashboard.recentWorkflows}
            </h2>
            <Link to="/workflows">
              <Button variant="ghost" size="sm">
                {t.common.view} {t.common.all}
                <ArrowRight className="h-4 w-4 ml-1" />
              </Button>
            </Link>
          </div>

          {workflows.length === 0 ? (
            <Card className="text-center py-12">
              <CardContent>
                <Activity className="h-12 w-12 mx-auto text-dark-600 mb-4" />
                <p className="text-dark-400 mb-4">{t.workflowList.noWorkflows}</p>
                <Link to="/workflows/new">
                  <Button>{t.workflowList.createFirst}</Button>
                </Link>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {workflows.map((workflow, index) => (
                <WorkflowCard key={workflow.workflow_id} workflow={workflow} index={index} />
              ))}
            </div>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-4">
          {/* Quick start */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Zap className="h-5 w-5 text-accent-yellow" />
                {t.dashboard.quickStart}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {[
                'Wettbewerbsanalyse für deutsche E-Ladestationen',
                'Marktanalyse: B2B SaaS DACH-Region',
                'KI im Finanzsektor Deutschland',
              ].map((topic, i) => (
                <Link
                  key={i}
                  to={`/workflows/new?topic=${encodeURIComponent(topic)}`}
                  className="block"
                >
                  <motion.div
                    whileHover={{ x: 4 }}
                    className="p-3 rounded-lg bg-dark-700/50 hover:bg-dark-700 text-sm text-dark-300 hover:text-dark-100 transition-colors"
                  >
                    {topic}
                  </motion.div>
                </Link>
              ))}
            </CardContent>
          </Card>

          {/* System health */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Server className="h-5 w-5" />
                {t.dashboard.systemHealth}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-2 mb-4">
                <span className={cn('status-dot', `status-dot-${healthStatus === 'healthy' ? 'completed' : healthStatus === 'degraded' ? 'running' : 'failed'}`)} />
                <span className={cn('font-medium', healthColor)}>
                  {t.dashboard[healthStatus as keyof typeof t.dashboard] || healthStatus}
                </span>
                <Badge variant="default" className="ml-auto">
                  v{healthData?.version || '1.0.0'}
                </Badge>
              </div>

              {healthData?.checks && (
                <div className="space-y-2 text-sm">
                  {Object.entries(healthData.checks).map(([key, value]) => (
                    <div key={key} className="flex items-center justify-between">
                      <span className="text-dark-400 capitalize">{key}</span>
                      <span className={value ? 'text-accent-green' : 'text-accent-red'}>
                        {value ? '●' : '○'}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
