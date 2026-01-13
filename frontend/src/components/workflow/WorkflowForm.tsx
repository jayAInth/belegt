import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Sparkles,
  ChevronDown,
  ChevronUp,
  Loader2,
  Play,
} from 'lucide-react'
import {
  Card,
  CardContent,
  Button,
  Input,
  Textarea,
  Select,
  Switch,
  Slider,
} from '@/components/ui'
import { useToast } from '@/components/ui/Toast'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { createWorkflow, getTopicSuggestions } from '@/api/workflows'
import type { WorkflowRequest } from '@/api/types'

export function WorkflowForm() {
  const navigate = useNavigate()
  const language = useLanguage()
  const t = getTranslation(language)
  const addToast = useToast()

  const [isLoading, setIsLoading] = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [loadingSuggestions, setLoadingSuggestions] = useState(false)

  // Form state
  const [formData, setFormData] = useState<WorkflowRequest>({
    topic: '',
    language: 'de',
    target_pages: 18,
    max_iterations: 4,
    include_swot: true,
    include_competitor_analysis: true,
    include_market_trends: true,
    include_recommendations: true,
    custom_sections: [],
    focus_companies: [],
    geographic_focus: 'Deutschland',
    industry_vertical: '',
    quality_threshold: 0.93,
  })

  // Load suggestions
  useEffect(() => {
    const loadSuggestions = async () => {
      setLoadingSuggestions(true)
      try {
        const data = await getTopicSuggestions(formData.industry_vertical || undefined)
        setSuggestions(data.suggestions)
      } catch (error) {
        console.error('Failed to load suggestions:', error)
      } finally {
        setLoadingSuggestions(false)
      }
    }
    loadSuggestions()
  }, [formData.industry_vertical])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!formData.topic || formData.topic.length < 10) {
      addToast({
        type: 'error',
        message: language === 'de'
          ? 'Das Thema muss mindestens 10 Zeichen lang sein'
          : 'Topic must be at least 10 characters',
      })
      return
    }

    setIsLoading(true)
    try {
      const response = await createWorkflow(formData)
      addToast({
        type: 'success',
        message: response.message,
      })
      navigate(`/workflows/${response.workflow_id}`)
    } catch (error) {
      addToast({
        type: 'error',
        message: error instanceof Error ? error.message : t.errors.saveFailed,
      })
    } finally {
      setIsLoading(false)
    }
  }

  const updateFormData = (updates: Partial<WorkflowRequest>) => {
    setFormData((prev) => ({ ...prev, ...updates }))
  }

  const industryOptions = [
    { value: '', label: t.workflow.selectIndustry },
    { value: 'automotive', label: t.industries.automotive },
    { value: 'energy', label: t.industries.energy },
    { value: 'finance', label: t.industries.finance },
    { value: 'technology', label: t.industries.technology },
    { value: 'healthcare', label: t.industries.healthcare },
    { value: 'manufacturing', label: t.industries.manufacturing },
    { value: 'retail', label: t.industries.retail },
    { value: 'logistics', label: t.industries.logistics },
  ]

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {/* Topic */}
      <Card>
        <CardContent className="pt-6">
          <Textarea
            label={t.workflow.topic}
            placeholder={t.workflow.topicPlaceholder}
            helperText={t.workflow.topicHelp}
            value={formData.topic}
            onChange={(e) => updateFormData({ topic: e.target.value })}
            rows={3}
            required
          />

          {/* Topic suggestions */}
          {suggestions.length > 0 && (
            <div className="mt-4">
              <p className="text-xs text-dark-400 mb-2 flex items-center gap-1">
                <Sparkles className="h-3 w-3" />
                {t.workflow.suggestedTopics}
              </p>
              <div className="flex flex-wrap gap-2">
                {loadingSuggestions ? (
                  <Loader2 className="h-4 w-4 animate-spin text-dark-500" />
                ) : (
                  suggestions.map((suggestion, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => updateFormData({ topic: suggestion })}
                      className="text-xs bg-dark-700 hover:bg-dark-600 text-dark-300 px-2 py-1 rounded transition-colors"
                    >
                      {suggestion}
                    </button>
                  ))
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Basic options */}
      <Card>
        <CardContent className="pt-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Select
              label={t.workflow.language}
              options={[
                { value: 'de', label: t.workflow.german },
                { value: 'en', label: t.workflow.english },
              ]}
              value={formData.language}
              onChange={(e) => updateFormData({ language: e.target.value as 'de' | 'en' })}
            />
            <Select
              label={t.workflow.industryVertical}
              options={industryOptions}
              value={formData.industry_vertical || ''}
              onChange={(e) => updateFormData({ industry_vertical: e.target.value || undefined })}
            />
          </div>

          <Slider
            label={t.workflow.targetPages}
            value={formData.target_pages}
            min={10}
            max={50}
            onChange={(e) => updateFormData({ target_pages: parseInt(e.target.value) })}
            valueFormatter={(v) => `${v} ${language === 'de' ? 'Seiten' : 'pages'}`}
          />

          <Slider
            label={t.workflow.maxIterations}
            value={formData.max_iterations}
            min={1}
            max={10}
            onChange={(e) => updateFormData({ max_iterations: parseInt(e.target.value) })}
          />

          {/* Toggles */}
          <div className="pt-4 border-t border-dark-700">
            <p className="text-sm font-medium text-dark-200 mb-3">{t.workflow.options}</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Switch
                checked={formData.include_swot!}
                onChange={(checked) => updateFormData({ include_swot: checked })}
                label={t.workflow.includeSWOT}
              />
              <Switch
                checked={formData.include_competitor_analysis!}
                onChange={(checked) => updateFormData({ include_competitor_analysis: checked })}
                label={t.workflow.includeCompetitor}
              />
              <Switch
                checked={formData.include_market_trends!}
                onChange={(checked) => updateFormData({ include_market_trends: checked })}
                label={t.workflow.includeMarketTrends}
              />
              <Switch
                checked={formData.include_recommendations!}
                onChange={(checked) => updateFormData({ include_recommendations: checked })}
                label={t.workflow.includeRecommendations}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Advanced options (collapsible) */}
      <Card>
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="w-full px-6 py-4 flex items-center justify-between text-left"
        >
          <span className="font-medium text-dark-200">{t.workflow.advanced}</span>
          {showAdvanced ? (
            <ChevronUp className="h-5 w-5 text-dark-400" />
          ) : (
            <ChevronDown className="h-5 w-5 text-dark-400" />
          )}
        </button>
        <AnimatePresence>
          {showAdvanced && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <CardContent className="pt-0 space-y-4 border-t border-dark-700">
                <Input
                  label={t.workflow.customSections}
                  placeholder="z.B. Technologietrends, Regulierung"
                  helperText={t.workflow.customSectionsHelp}
                  value={formData.custom_sections?.join(', ') || ''}
                  onChange={(e) =>
                    updateFormData({
                      custom_sections: e.target.value
                        .split(',')
                        .map((s) => s.trim())
                        .filter(Boolean),
                    })
                  }
                />
                <Input
                  label={t.workflow.focusCompanies}
                  placeholder="z.B. EnBW, Ionity, Tesla"
                  helperText={t.workflow.focusCompaniesHelp}
                  value={formData.focus_companies?.join(', ') || ''}
                  onChange={(e) =>
                    updateFormData({
                      focus_companies: e.target.value
                        .split(',')
                        .map((s) => s.trim())
                        .filter(Boolean),
                    })
                  }
                />
                <Input
                  label={t.workflow.geographicFocus}
                  value={formData.geographic_focus}
                  onChange={(e) => updateFormData({ geographic_focus: e.target.value })}
                />
                <Slider
                  label={t.workflow.qualityThreshold}
                  value={Math.round(formData.quality_threshold! * 100)}
                  min={50}
                  max={100}
                  onChange={(e) =>
                    updateFormData({ quality_threshold: parseInt(e.target.value) / 100 })
                  }
                  valueFormatter={(v) => `${v}%`}
                />
              </CardContent>
            </motion.div>
          )}
        </AnimatePresence>
      </Card>

      {/* Submit button */}
      <div className="flex justify-end">
        <Button
          type="submit"
          size="lg"
          loading={isLoading}
          icon={<Play className="h-4 w-4" />}
        >
          {t.workflow.startWorkflow}
        </Button>
      </div>
    </form>
  )
}
