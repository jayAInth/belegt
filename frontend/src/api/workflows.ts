import { apiClient } from './client'
import type {
  WorkflowRequest,
  WorkflowResponse,
  WorkflowStatusResponse,
  WorkflowResultResponse,
  WorkflowListResponse,
  WorkflowCancelRequest,
  FeedbackRequest,
  TopicSuggestion,
  LanguagesResponse,
  HealthResponse,
} from './types'

// Workflow CRUD operations
export async function createWorkflow(data: WorkflowRequest): Promise<WorkflowResponse> {
  return apiClient.post<WorkflowResponse>('/workflows', data)
}

export async function getWorkflowStatus(workflowId: string): Promise<WorkflowStatusResponse> {
  return apiClient.get<WorkflowStatusResponse>(`/workflows/${workflowId}`)
}

export async function getWorkflowResult(workflowId: string): Promise<WorkflowResultResponse> {
  return apiClient.get<WorkflowResultResponse>(`/workflows/${workflowId}/result`)
}

export async function listWorkflows(
  status?: string,
  limit: number = 20
): Promise<WorkflowListResponse> {
  const params = new URLSearchParams()
  if (status) params.append('status', status)
  params.append('limit', limit.toString())

  return apiClient.get<WorkflowListResponse>(`/workflows?${params.toString()}`)
}

export async function cancelWorkflow(
  workflowId: string,
  reason?: string
): Promise<{ workflow_id: string; status: string; message: string }> {
  const data: WorkflowCancelRequest = { workflow_id: workflowId, reason }
  return apiClient.post(`/workflows/${workflowId}/cancel`, data)
}

export async function submitFeedback(data: FeedbackRequest): Promise<{ message: string; workflow_id: string }> {
  return apiClient.post(`/workflows/${data.workflow_id}/feedback`, data)
}

// Download report - returns URL for direct download
export function getReportDownloadUrl(workflowId: string): string {
  const baseUrl = import.meta.env.VITE_API_URL || ''
  return `${baseUrl}/api/v1/workflows/${workflowId}/download`
}

// Utility endpoints
export async function getTopicSuggestions(industry?: string): Promise<TopicSuggestion> {
  const params = industry ? `?industry=${encodeURIComponent(industry)}` : ''
  return apiClient.get<TopicSuggestion>(`/topics/suggestions${params}`)
}

export async function getSupportedLanguages(): Promise<LanguagesResponse> {
  return apiClient.get<LanguagesResponse>('/languages')
}

// Health check
export async function getHealthStatus(): Promise<HealthResponse> {
  return apiClient.healthCheck() as Promise<HealthResponse>
}

// Audit trail
export async function getAuditTrail(workflowId: string): Promise<{
  workflow_id: string
  events: unknown[]
  total: number
}> {
  return apiClient.get(`/audit/${workflowId}`)
}

// SSE stream for real-time updates
export function subscribeToWorkflowUpdates(
  workflowId: string,
  onMessage: (data: WorkflowStatusResponse) => void,
  onError?: (error: Event) => void
): () => void {
  const eventSource = apiClient.createEventSource(`/workflows/${workflowId}/stream`)

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      onMessage(data)
    } catch (e) {
      console.error('Failed to parse SSE event:', e)
    }
  }

  eventSource.onerror = (error) => {
    if (onError) {
      onError(error)
    }
    eventSource.close()
  }

  // Return cleanup function
  return () => {
    eventSource.close()
  }
}
