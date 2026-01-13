import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Language } from '@/i18n'

interface Toast {
  id: string
  type: 'success' | 'error' | 'warning' | 'info'
  message: string
  duration?: number
}

interface AppState {
  // Language
  language: Language
  setLanguage: (lang: Language) => void

  // Sidebar
  sidebarOpen: boolean
  setSidebarOpen: (open: boolean) => void
  toggleSidebar: () => void

  // Toasts
  toasts: Toast[]
  addToast: (toast: Omit<Toast, 'id'>) => void
  removeToast: (id: string) => void

  // Active workflow being viewed
  activeWorkflowId: string | null
  setActiveWorkflowId: (id: string | null) => void
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      // Language - default to German
      language: 'de',
      setLanguage: (lang) => set({ language: lang }),

      // Sidebar
      sidebarOpen: true,
      setSidebarOpen: (open) => set({ sidebarOpen: open }),
      toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),

      // Toasts
      toasts: [],
      addToast: (toast) =>
        set((state) => ({
          toasts: [
            ...state.toasts,
            { ...toast, id: `toast-${Date.now()}-${Math.random()}` },
          ],
        })),
      removeToast: (id) =>
        set((state) => ({
          toasts: state.toasts.filter((t) => t.id !== id),
        })),

      // Active workflow
      activeWorkflowId: null,
      setActiveWorkflowId: (id) => set({ activeWorkflowId: id }),
    }),
    {
      name: 'workflow-automator-storage',
      partialize: (state) => ({
        language: state.language,
        sidebarOpen: state.sidebarOpen,
      }),
    }
  )
)

// Selectors
export const useLanguage = () => useAppStore((state) => state.language)
export const useSetLanguage = () => useAppStore((state) => state.setLanguage)
export const useSidebarOpen = () => useAppStore((state) => state.sidebarOpen)
export const useToasts = () => useAppStore((state) => state.toasts)
export const useAddToast = () => useAppStore((state) => state.addToast)
export const useRemoveToast = () => useAppStore((state) => state.removeToast)
