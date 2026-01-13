import { useState, useEffect } from 'react'
import { subscribeToWorkflowUpdates } from '@/api/workflows'
import type { WorkflowStatusResponse } from '@/api/types'

interface UseWorkflowSSEOptions {
  enabled?: boolean
  onStatusChange?: (status: WorkflowStatusResponse) => void
  onError?: (error: Event) => void
}

export function useWorkflowSSE(
  workflowId: string | undefined,
  options: UseWorkflowSSEOptions = {}
) {
  const { enabled = true, onStatusChange, onError } = options
  const [status, setStatus] = useState<WorkflowStatusResponse | null>(null)
  const [isConnected, setIsConnected] = useState(false)
  const [error, setError] = useState<Error | null>(null)

  useEffect(() => {
    if (!workflowId || !enabled) {
      setIsConnected(false)
      return
    }

    setIsConnected(true)

    const unsubscribe = subscribeToWorkflowUpdates(
      workflowId,
      (data) => {
        setStatus(data)
        setError(null)
        onStatusChange?.(data)

        // Auto-disconnect on terminal states
        if (['completed', 'failed', 'cancelled'].includes(data.status)) {
          setIsConnected(false)
        }
      },
      (err) => {
        setError(new Error('SSE connection failed'))
        setIsConnected(false)
        onError?.(err)
      }
    )

    return () => {
      unsubscribe()
      setIsConnected(false)
    }
  }, [workflowId, enabled, onStatusChange, onError])

  return {
    status,
    isConnected,
    error,
  }
}
