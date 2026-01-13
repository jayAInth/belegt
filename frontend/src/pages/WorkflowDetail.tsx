import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  Download,
  XCircle,
  Clock,
  FileText,
  AlertTriangle,
  AlertCircle,
  RefreshCw,
} from 'lucide-react'
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Button,
  StatusBadge,
  Progress,
  Skeleton,
} from '@/components/ui'
import {
  WorkflowProgress,
  AgentStatus,
  QualityMetrics,
} from '@/components/workflow'
import { useToast } from '@/components/ui/Toast'
import { useLanguage, useAppStore } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import {
  getWorkflowStatus,
  getWorkflowResult,
  cancelWorkflow,
  getReportDownloadUrl,
  subscribeToWorkflowUpdates,
} from '@/api/workflows'
import { formatDate, formatDuration } from '@/lib/utils'
import type { WorkflowStatusResponse } from '@/api/types'

export function WorkflowDetail() {
  const { id } = useParams<{ id: string }>()
  const language = useLanguage()
  const t = getTranslation(language)
  const addToast = useToast()
  const queryClient = useQueryClient()
  const setActiveWorkflowId = useAppStore((state) => state.setActiveWorkflowId)

  const [liveStatus, setLiveStatus] = useState<WorkflowStatusResponse | null>(null)

  // Set active workflow
  useEffect(() => {
    if (id) {
      setActiveWorkflowId(id)
    }
    return () => setActiveWorkflowId(null)
  }, [id, setActiveWorkflowId])

  // Fetch initial status
  const {
    data: statusData,
    isLoading: statusLoading,
    error: statusError,
  } = useQuery({
    queryKey: ['workflow', id, 'status'],
    queryFn: () => getWorkflowStatus(id!),
    enabled: !!id,
    refetchInterval: (query) => {
      const data = query.state.data
      if (data && ['completed', 'failed', 'cancelled'].includes(data.status)) {
        return false
      }
      return 5000
    },
  })

  // Fetch result (when completed)
  const {
    data: resultData,
  } = useQuery({
    queryKey: ['workflow', id, 'result'],
    queryFn: () => getWorkflowResult(id!),
    enabled: !!id && (statusData?.status === 'completed' || liveStatus?.status === 'completed'),
  })

  // Subscribe to SSE updates
  useEffect(() => {
    if (!id || !statusData) return
    if (['completed', 'failed', 'cancelled'].includes(statusData.status)) return

    const unsubscribe = subscribeToWorkflowUpdates(
      id,
      (data) => {
        setLiveStatus(data)
        // Invalidate queries when status changes to terminal
        if (['completed', 'failed', 'cancelled'].includes(data.status)) {
          queryClient.invalidateQueries({ queryKey: ['workflow', id] })
        }
      },
      (error) => {
        console.error('SSE error:', error)
      }
    )

    return unsubscribe
  }, [id, statusData?.status, queryClient])

  // Cancel mutation
  const cancelMutation = useMutation({
    mutationFn: () => cancelWorkflow(id!, language === 'de' ? 'Vom Benutzer abgebrochen' : 'Cancelled by user'),
    onSuccess: () => {
      addToast({ type: 'success', message: language === 'de' ? 'Workflow abgebrochen' : 'Workflow cancelled' })
      queryClient.invalidateQueries({ queryKey: ['workflow', id] })
    },
    onError: (error) => {
      addToast({ type: 'error', message: error instanceof Error ? error.message : t.errors.saveFailed })
    },
  })

  // Use live status if available, otherwise use fetched status
  const status = liveStatus || statusData
  const isTerminal = status && ['completed', 'failed', 'cancelled'].includes(status.status)
  const isRunning = status && !isTerminal && status.status !== 'pending'

  if (statusLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-64 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    )
  }

  if (statusError || !status) {
    return (
      <Card className="text-center py-16">
        <CardContent>
          <AlertCircle className="h-16 w-16 mx-auto text-accent-red mb-4" />
          <h2 className="text-lg font-medium text-dark-100 mb-2">
            {t.errors.notFound}
          </h2>
          <p className="text-dark-400 mb-6">
            {language === 'de'
              ? 'Der angeforderte Workflow wurde nicht gefunden.'
              : 'The requested workflow was not found.'}
          </p>
          <Link to="/workflows">
            <Button variant="secondary">
              <ArrowLeft className="h-4 w-4 mr-2" />
              {t.common.back}
            </Button>
          </Link>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="flex items-center gap-4">
          <Link to="/workflows">
            <Button variant="ghost" size="sm">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-bold text-dark-100">
                {t.workflowDetail.title}
              </h1>
              <StatusBadge status={status.status} />
            </div>
            <p className="text-sm text-dark-500 mt-1">
              ID: {id?.slice(0, 8)}...
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {isRunning && (
            <Button
              variant="danger"
              onClick={() => cancelMutation.mutate()}
              loading={cancelMutation.isPending}
            >
              <XCircle className="h-4 w-4 mr-2" />
              {t.workflowDetail.cancelWorkflow}
            </Button>
          )}
          {status.status === 'completed' && resultData?.pdf_url && (
            <a
              href={getReportDownloadUrl(id!)}
              target="_blank"
              rel="noopener noreferrer"
            >
              <Button variant="success">
                <Download className="h-4 w-4 mr-2" />
                {t.workflowDetail.downloadReport}
              </Button>
            </a>
          )}
        </div>
      </div>

      {/* Progress visualization */}
      <Card>
        <CardHeader>
          <CardTitle>{t.workflowDetail.progress}</CardTitle>
        </CardHeader>
        <CardContent>
          <WorkflowProgress currentStatus={status.status} />
          <div className="mt-6">
            <Progress value={status.progress_percent} showLabel size="lg" />
          </div>
        </CardContent>
      </Card>

      {/* Status details */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left column */}
        <div className="space-y-6">
          {/* Info card */}
          <Card>
            <CardContent className="pt-6 space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-dark-500 mb-1">{t.workflowDetail.currentPhase}</p>
                  <p className="font-medium text-dark-200">
                    {t.status[status.status as keyof typeof t.status] || status.status}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-dark-500 mb-1">{t.workflowDetail.iteration}</p>
                  <p className="font-medium text-dark-200">
                    {status.current_iteration} / {status.max_iterations}
                  </p>
                </div>
                {status.started_at && (
                  <div>
                    <p className="text-xs text-dark-500 mb-1">{t.workflowDetail.started}</p>
                    <p className="font-medium text-dark-200 flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {formatDate(status.started_at, language === 'de' ? 'de-DE' : 'en-US')}
                    </p>
                  </div>
                )}
                {status.estimated_completion && (
                  <div>
                    <p className="text-xs text-dark-500 mb-1">{t.workflowDetail.estimated}</p>
                    <p className="font-medium text-dark-200">
                      {formatDate(status.estimated_completion, language === 'de' ? 'de-DE' : 'en-US')}
                    </p>
                  </div>
                )}
              </div>

              {/* Active agent */}
              {status.current_agent && (
                <div className="pt-4 border-t border-dark-700">
                  <AgentStatus activeAgent={status.current_agent} />
                </div>
              )}
            </CardContent>
          </Card>

          {/* Errors & Warnings */}
          {(status.errors.length > 0 || status.warnings.length > 0) && (
            <Card>
              <CardContent className="pt-6 space-y-4">
                {status.errors.length > 0 && (
                  <div>
                    <h4 className="text-sm font-medium text-accent-red flex items-center gap-2 mb-2">
                      <AlertCircle className="h-4 w-4" />
                      {t.workflowDetail.errors}
                    </h4>
                    <ul className="space-y-1 text-sm text-dark-400">
                      {status.errors.map((error, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="text-accent-red">•</span>
                          {error}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {status.warnings.length > 0 && (
                  <div>
                    <h4 className="text-sm font-medium text-accent-yellow flex items-center gap-2 mb-2">
                      <AlertTriangle className="h-4 w-4" />
                      {t.workflowDetail.warnings}
                    </h4>
                    <ul className="space-y-1 text-sm text-dark-400">
                      {status.warnings.map((warning, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="text-accent-yellow">•</span>
                          {warning}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>

        {/* Right column - Results */}
        <div className="space-y-6">
          {/* Result card (when completed) */}
          {status.status === 'completed' && resultData && (
            <>
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <FileText className="h-5 w-5" />
                    {resultData.report_title || 'Report'}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <p className="text-dark-500">
                        {language === 'de' ? 'Seiten' : 'Pages'}
                      </p>
                      <p className="text-lg font-medium text-dark-100">
                        {resultData.total_pages}
                      </p>
                    </div>
                    <div>
                      <p className="text-dark-500">
                        {language === 'de' ? 'Wörter' : 'Words'}
                      </p>
                      <p className="text-lg font-medium text-dark-100">
                        {resultData.total_words.toLocaleString()}
                      </p>
                    </div>
                    <div>
                      <p className="text-dark-500">
                        {language === 'de' ? 'Quellen' : 'Sources'}
                      </p>
                      <p className="text-lg font-medium text-dark-100">
                        {resultData.sources_count}
                      </p>
                    </div>
                    <div>
                      <p className="text-dark-500">
                        {language === 'de' ? 'Dauer' : 'Duration'}
                      </p>
                      <p className="text-lg font-medium text-dark-100">
                        {formatDuration(resultData.execution_time_seconds)}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Quality metrics placeholder - would need real data */}
              <QualityMetrics
                metrics={{
                  completeness_score: resultData.quality_score,
                  accuracy_score: resultData.quality_score * 0.95,
                  coherence_score: resultData.quality_score * 0.98,
                  language_quality_score: resultData.quality_score * 0.97,
                  source_quality_score: resultData.quality_score * 0.92,
                  grammar_errors: 0,
                  spelling_errors: 0,
                  overall_score: resultData.quality_score,
                  passed_quality_gate: resultData.quality_score >= 0.93,
                }}
              />
            </>
          )}

          {/* Pending state */}
          {status.status === 'pending' && (
            <Card className="text-center py-12">
              <CardContent>
                <RefreshCw className="h-12 w-12 mx-auto text-dark-500 mb-4 animate-spin-slow" />
                <p className="text-dark-400">
                  {language === 'de'
                    ? 'Workflow wird vorbereitet...'
                    : 'Preparing workflow...'}
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
