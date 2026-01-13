import { motion } from 'framer-motion'
import { FileText } from 'lucide-react'
import { WorkflowForm } from '@/components/workflow'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'

export function NewWorkflow() {
  const language = useLanguage()
  const t = getTranslation(language)

  return (
    <div className="max-w-3xl mx-auto">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <div className="flex items-center gap-3 mb-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-500/20">
            <FileText className="h-5 w-5 text-primary-400" />
          </div>
          <h1 className="text-2xl font-bold text-dark-100">
            {t.workflow.createNew}
          </h1>
        </div>
        <p className="text-dark-400 ml-13">
          {language === 'de'
            ? 'Konfigurieren Sie Ihren Marktforschungsbericht'
            : 'Configure your market research report'}
        </p>
      </motion.div>

      {/* Form */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
      >
        <WorkflowForm />
      </motion.div>
    </div>
  )
}
