import { motion } from 'framer-motion'
import { Settings as SettingsIcon, Globe, Palette, Server } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent, Select } from '@/components/ui'
import { useLanguage, useSetLanguage } from '@/store/useAppStore'
import { getTranslation, type Language } from '@/i18n'

export function Settings() {
  const language = useLanguage()
  const setLanguage = useSetLanguage()
  const t = getTranslation(language)

  const languageOptions = [
    { value: 'de', label: 'Deutsch' },
    { value: 'en', label: 'English' },
  ]

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-8"
      >
        <div className="flex items-center gap-3 mb-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-500/20">
            <SettingsIcon className="h-5 w-5 text-primary-400" />
          </div>
          <h1 className="text-2xl font-bold text-dark-100">{t.settings.title}</h1>
        </div>
      </motion.div>

      {/* Language */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
      >
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe className="h-5 w-5" />
              {t.settings.language}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Select
              options={languageOptions}
              value={language}
              onChange={(e) => setLanguage(e.target.value as Language)}
              className="max-w-xs"
            />
            <p className="text-xs text-dark-500 mt-2">
              {language === 'de'
                ? 'Ändert die Sprache der Benutzeroberfläche'
                : 'Changes the user interface language'}
            </p>
          </CardContent>
        </Card>
      </motion.div>

      {/* Theme (placeholder - dark theme only for now) */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
      >
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Palette className="h-5 w-5" />
              {t.settings.theme}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex gap-3">
              <button
                className="flex flex-col items-center gap-2 p-4 rounded-lg bg-dark-700 border-2 border-primary-500"
              >
                <div className="w-16 h-12 rounded bg-dark-900 border border-dark-600" />
                <span className="text-xs text-dark-200">{t.settings.dark}</span>
              </button>
              <button
                disabled
                className="flex flex-col items-center gap-2 p-4 rounded-lg bg-dark-800 border border-dark-700 opacity-50 cursor-not-allowed"
              >
                <div className="w-16 h-12 rounded bg-white border border-gray-300" />
                <span className="text-xs text-dark-500">{t.settings.light}</span>
              </button>
            </div>
            <p className="text-xs text-dark-500 mt-3">
              {language === 'de'
                ? 'Helles Design kommt bald'
                : 'Light theme coming soon'}
            </p>
          </CardContent>
        </Card>
      </motion.div>

      {/* API Configuration */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
      >
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-5 w-5" />
              {t.settings.apiUrl}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="bg-dark-700 rounded-lg px-4 py-3 font-mono text-sm text-dark-300">
              {import.meta.env.VITE_API_URL || 'http://localhost:8000'}
            </div>
            <p className="text-xs text-dark-500 mt-2">
              {language === 'de'
                ? 'Konfiguriert über Umgebungsvariable VITE_API_URL'
                : 'Configured via environment variable VITE_API_URL'}
            </p>
          </CardContent>
        </Card>
      </motion.div>
    </div>
  )
}
