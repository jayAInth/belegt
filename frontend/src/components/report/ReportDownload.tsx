import { useState } from 'react'
import { motion } from 'framer-motion'
import { Download, CheckCircle, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui'
import { useLanguage } from '@/store/useAppStore'
import { getReportDownloadUrl } from '@/api/workflows'

interface ReportDownloadProps {
  workflowId: string
  disabled?: boolean
}

export function ReportDownload({ workflowId, disabled = false }: ReportDownloadProps) {
  const language = useLanguage()
  const [downloading, setDownloading] = useState(false)
  const [downloaded, setDownloaded] = useState(false)

  const handleDownload = async () => {
    setDownloading(true)

    try {
      const url = getReportDownloadUrl(workflowId)
      const link = document.createElement('a')
      link.href = url
      link.download = `bericht_${workflowId.slice(0, 8)}.pdf`
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)

      setDownloaded(true)
      setTimeout(() => setDownloaded(false), 3000)
    } catch (error) {
      console.error('Download failed:', error)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
    >
      <Button
        variant={downloaded ? 'success' : 'primary'}
        onClick={handleDownload}
        disabled={disabled || downloading}
        className="w-full sm:w-auto"
      >
        {downloading ? (
          <>
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            {language === 'de' ? 'Lädt...' : 'Downloading...'}
          </>
        ) : downloaded ? (
          <>
            <CheckCircle className="h-4 w-4 mr-2" />
            {language === 'de' ? 'Heruntergeladen!' : 'Downloaded!'}
          </>
        ) : (
          <>
            <Download className="h-4 w-4 mr-2" />
            {language === 'de' ? 'PDF herunterladen' : 'Download PDF'}
          </>
        )}
      </Button>
    </motion.div>
  )
}
