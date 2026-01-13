// Workflow Status Enum
export type WorkflowStatus =
  | 'pending'
  | 'initializing'
  | 'researching'
  | 'analyzing'
  | 'writing'
  | 'editing'
  | 'iterating'
  | 'quality_check'
  | 'generating_pdf'
  | 'completed'
  | 'failed'
  | 'cancelled'

// Agent Roles
export type AgentRole = 'coordinator' | 'researcher' | 'analyst' | 'writer' | 'editor'

// Request Types
export interface WorkflowRequest {
  topic: string
  language?: 'de' | 'en'
  target_pages?: number
  max_iterations?: number
  include_swot?: boolean
  include_competitor_analysis?: boolean
  include_market_trends?: boolean
  include_recommendations?: boolean
  custom_sections?: string[]
  focus_companies?: string[]
  geographic_focus?: string
  industry_vertical?: string
  quality_threshold?: number
}

export interface WorkflowCancelRequest {
  workflow_id: string
  reason?: string
}

export interface FeedbackRequest {
  workflow_id: string
  rating: number
  feedback_text?: string
  accuracy_issues?: string[]
  missing_topics?: string[]
}

// Response Types
export interface WorkflowResponse {
  workflow_id: string
  status: string
  message: string
  estimated_time_minutes: number
}

export interface WorkflowStatusResponse {
  workflow_id: string
  status: WorkflowStatus
  current_phase: string
  current_iteration: number
  max_iterations: number
  progress_percent: number
  current_agent?: string
  errors: string[]
  warnings: string[]
  started_at?: string
  estimated_completion?: string
}

export interface WorkflowResultResponse {
  workflow_id: string
  success: boolean
  status: string
  pdf_url?: string
  report_title?: string
  total_pages: number
  total_words: number
  sources_count: number
  iterations_completed: number
  quality_score: number
  execution_time_seconds: number
  error_message?: string
}

export interface WorkflowListItem {
  workflow_id: string
  status: WorkflowStatus
  topic: string
  created_at: string
  progress_percent: number
}

export interface WorkflowListResponse {
  workflows: WorkflowListItem[]
  total: number
}

export interface HealthResponse {
  status: 'healthy' | 'degraded' | 'offline'
  version: string
  environment: string
  checks: {
    api: boolean
    orchestrator: boolean
    pdf_generator: boolean
    llm: boolean
  }
  timestamp: string
}

export interface TopicSuggestion {
  suggestions: string[]
}

export interface LanguageOption {
  code: string
  name: string
  default: boolean
}

export interface LanguagesResponse {
  languages: LanguageOption[]
}

// Quality Metrics
export interface QualityMetrics {
  completeness_score: number
  accuracy_score: number
  coherence_score: number
  language_quality_score: number
  source_quality_score: number
  grammar_errors: number
  spelling_errors: number
  overall_score: number
  passed_quality_gate: boolean
}

// SSE Event Data
export interface WorkflowSSEEvent {
  workflow_id: string
  status: WorkflowStatus
  current_phase: string
  current_iteration: number
  max_iterations: number
  progress_percent: number
  current_agent?: string
  errors: string[]
  warnings: string[]
  quality_metrics?: QualityMetrics
}

// API Error
export interface APIError {
  error: boolean
  message: string
  status_code: number
}
