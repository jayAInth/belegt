import { useCallback } from 'react'
import { useAddToast } from '@/store/useAppStore'

type ToastType = 'success' | 'error' | 'warning' | 'info'

interface ToastOptions {
  duration?: number
}

export function useToast() {
  const addToast = useAddToast()

  const toast = useCallback(
    (type: ToastType, message: string, options?: ToastOptions) => {
      addToast({
        type,
        message,
        duration: options?.duration,
      })
    },
    [addToast]
  )

  const success = useCallback(
    (message: string, options?: ToastOptions) => {
      toast('success', message, options)
    },
    [toast]
  )

  const error = useCallback(
    (message: string, options?: ToastOptions) => {
      toast('error', message, options)
    },
    [toast]
  )

  const warning = useCallback(
    (message: string, options?: ToastOptions) => {
      toast('warning', message, options)
    },
    [toast]
  )

  const info = useCallback(
    (message: string, options?: ToastOptions) => {
      toast('info', message, options)
    },
    [toast]
  )

  return {
    toast,
    success,
    error,
    warning,
    info,
  }
}
