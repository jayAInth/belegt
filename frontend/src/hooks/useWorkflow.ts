import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  createWorkflow,
  getWorkflowStatus,
  getWorkflowResult,
  listWorkflows,
  cancelWorkflow,
  submitFeedback,
} from '@/api/workflows'
import type { WorkflowRequest, FeedbackRequest } from '@/api/types'

export function useWorkflows(status?: string, limit: number = 20) {
  return useQuery({
    queryKey: ['workflows', status, limit],
    queryFn: () => listWorkflows(status, limit),
    refetchInterval: 15000,
  })
}

export function useWorkflowStatus(workflowId: string | undefined) {
  return useQuery({
    queryKey: ['workflow', workflowId, 'status'],
    queryFn: () => getWorkflowStatus(workflowId!),
    enabled: !!workflowId,
    refetchInterval: (query) => {
      const data = query.state.data
      if (data && ['completed', 'failed', 'cancelled'].includes(data.status)) {
        return false
      }
      return 5000
    },
  })
}

export function useWorkflowResult(workflowId: string | undefined, enabled: boolean = true) {
  return useQuery({
    queryKey: ['workflow', workflowId, 'result'],
    queryFn: () => getWorkflowResult(workflowId!),
    enabled: !!workflowId && enabled,
  })
}

export function useCreateWorkflow() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: WorkflowRequest) => createWorkflow(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workflows'] })
    },
  })
}

export function useCancelWorkflow() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ workflowId, reason }: { workflowId: string; reason?: string }) =>
      cancelWorkflow(workflowId, reason),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['workflow', variables.workflowId] })
      queryClient.invalidateQueries({ queryKey: ['workflows'] })
    },
  })
}

export function useSubmitFeedback() {
  return useMutation({
    mutationFn: (data: FeedbackRequest) => submitFeedback(data),
  })
}
