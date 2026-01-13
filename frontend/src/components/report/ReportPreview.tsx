import { motion } from 'framer-motion'
import { FileText, Download, ExternalLink } from 'lucide-react'
import { Card, CardContent, Button } from '@/components/ui'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { getReportDownloadUrl } from '@/api/workflows'
import type { WorkflowResultResponse } from '@/api/types'

interface ReportPreviewProps {
  result: WorkflowResultResponse
  workflowId: string
}

export function ReportPreview({ result, workflowId }: ReportPreviewProps) {
  const language = useLanguage()
  const t = getTranslation(language)

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
    >
      <Card className="overflow-hidden">
        {/* Header with gradient */}
        <div className="bg-gradient-to-r from-primary-600 to-primary-500 p-6">
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-white/20">
                <FileText className="h-6 w-6 text-white" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-white">
                  {result.report_title || 'Marktforschungsbericht'}
                </h3>
                <p className="text-primary-100 text-sm">
                  {result.total_pages} {language === 'de' ? 'Seiten' : 'pages'} • {result.total_words.toLocaleString()} {language === 'de' ? 'Wörter' : 'words'}
                </p>
              </div>
            </div>
          </div>
        </div>

        <CardContent className="pt-6">
          {/* Stats */}
          <div className="grid grid-cols-3 gap-4 mb-6">
            <div className="text-center p-3 rounded-lg bg-dark-700/50">
              <p className="text-2xl font-bold text-dark-100">{result.sources_count}</p>
              <p className="text-xs text-dark-400">
                {language === 'de' ? 'Quellen' : 'Sources'}
              </p>
            </div>
            <div className="text-center p-3 rounded-lg bg-dark-700/50">
              <p className="text-2xl font-bold text-dark-100">{result.iterations_completed}</p>
              <p className="text-xs text-dark-400">
                {language === 'de' ? 'Iterationen' : 'Iterations'}
              </p>
            </div>
            <div className="text-center p-3 rounded-lg bg-dark-700/50">
              <p className="text-2xl font-bold text-accent-green">{Math.round(result.quality_score * 100)}%</p>
              <p className="text-xs text-dark-400">
                {language === 'de' ? 'Qualität' : 'Quality'}
              </p>
            </div>
          </div>

          {/* Actions */}
          <div className="flex gap-3">
            <a
              href={getReportDownloadUrl(workflowId)}
              download
              className="flex-1"
            >
              <Button variant="primary" className="w-full">
                <Download className="h-4 w-4 mr-2" />
                {t.workflowDetail.downloadReport}
              </Button>
            </a>
            <a
              href={getReportDownloadUrl(workflowId)}
              target="_blank"
              rel="noopener noreferrer"
            >
              <Button variant="secondary">
                <ExternalLink className="h-4 w-4" />
              </Button>
            </a>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  )
}
