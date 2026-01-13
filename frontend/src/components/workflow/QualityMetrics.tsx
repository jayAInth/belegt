import { motion } from 'framer-motion'
import {
  CheckCircle2,
  Target,
  BookOpen,
  Languages,
  Link2,
} from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent, CircularProgress } from '@/components/ui'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { cn } from '@/lib/utils'
import type { QualityMetrics as QualityMetricsType } from '@/api/types'

interface QualityMetricsProps {
  metrics: QualityMetricsType
  className?: string
}

interface MetricItemProps {
  icon: React.ReactNode
  label: string
  value: number
  delay?: number
}

function MetricItem({ icon, label, value, delay = 0 }: MetricItemProps) {
  const percentage = Math.round(value * 100)
  const getColor = () => {
    if (percentage >= 90) return 'text-accent-green'
    if (percentage >= 70) return 'text-accent-yellow'
    return 'text-accent-red'
  }

  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay }}
      className="flex items-center justify-between py-2"
    >
      <div className="flex items-center gap-2 text-dark-300">
        <span className="text-dark-500">{icon}</span>
        <span className="text-sm">{label}</span>
      </div>
      <div className={cn('font-medium', getColor())}>
        {percentage}%
      </div>
    </motion.div>
  )
}

export function QualityMetrics({ metrics, className }: QualityMetricsProps) {
  const language = useLanguage()
  const t = getTranslation(language)

  const overallScore = Math.round(metrics.overall_score * 100)

  const metricItems = [
    {
      icon: <CheckCircle2 className="h-4 w-4" />,
      label: language === 'de' ? 'Vollständigkeit' : 'Completeness',
      value: metrics.completeness_score,
    },
    {
      icon: <Target className="h-4 w-4" />,
      label: language === 'de' ? 'Genauigkeit' : 'Accuracy',
      value: metrics.accuracy_score,
    },
    {
      icon: <BookOpen className="h-4 w-4" />,
      label: language === 'de' ? 'Kohärenz' : 'Coherence',
      value: metrics.coherence_score,
    },
    {
      icon: <Languages className="h-4 w-4" />,
      label: language === 'de' ? 'Sprachqualität' : 'Language Quality',
      value: metrics.language_quality_score,
    },
    {
      icon: <Link2 className="h-4 w-4" />,
      label: language === 'de' ? 'Quellenqualität' : 'Source Quality',
      value: metrics.source_quality_score,
    },
  ]

  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>{t.workflowDetail.quality}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col md:flex-row gap-6">
          {/* Overall score */}
          <div className="flex flex-col items-center">
            <CircularProgress
              value={overallScore}
              size={100}
              strokeWidth={6}
            />
            <p className="mt-2 text-sm text-dark-400">
              {language === 'de' ? 'Gesamtbewertung' : 'Overall Score'}
            </p>
            {metrics.passed_quality_gate && (
              <div className="mt-2 flex items-center gap-1 text-accent-green text-xs">
                <CheckCircle2 className="h-3 w-3" />
                {language === 'de' ? 'Qualitätsprüfung bestanden' : 'Quality gate passed'}
              </div>
            )}
          </div>

          {/* Individual metrics */}
          <div className="flex-1 divide-y divide-dark-700">
            {metricItems.map((item, index) => (
              <MetricItem
                key={item.label}
                icon={item.icon}
                label={item.label}
                value={item.value}
                delay={index * 0.1}
              />
            ))}
          </div>
        </div>

        {/* Errors/Issues */}
        {(metrics.grammar_errors > 0 || metrics.spelling_errors > 0) && (
          <div className="mt-4 pt-4 border-t border-dark-700">
            <div className="flex gap-4 text-sm">
              {metrics.grammar_errors > 0 && (
                <span className="text-accent-yellow">
                  {metrics.grammar_errors} {language === 'de' ? 'Grammatikfehler' : 'grammar errors'}
                </span>
              )}
              {metrics.spelling_errors > 0 && (
                <span className="text-accent-yellow">
                  {metrics.spelling_errors} {language === 'de' ? 'Rechtschreibfehler' : 'spelling errors'}
                </span>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
