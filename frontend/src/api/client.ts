import type { APIError } from './types'

const API_BASE_URL = import.meta.env.VITE_API_URL || ''
const API_PREFIX = '/api/v1'

class APIClient {
  private baseUrl: string

  constructor() {
    this.baseUrl = `${API_BASE_URL}${API_PREFIX}`
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`

    const defaultHeaders: HeadersInit = {
      'Content-Type': 'application/json',
    }

    const config: RequestInit = {
      ...options,
      headers: {
        ...defaultHeaders,
        ...options.headers,
      },
    }

    const response = await fetch(url, config)

    if (!response.ok) {
      const error: APIError = await response.json().catch(() => ({
        error: true,
        message: response.statusText,
        status_code: response.status,
      }))
      throw new Error(error.message || `HTTP error ${response.status}`)
    }

    return response.json()
  }

  async get<T>(endpoint: string): Promise<T> {
    return this.request<T>(endpoint, { method: 'GET' })
  }

  async post<T>(endpoint: string, data?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: data ? JSON.stringify(data) : undefined,
    })
  }

  async put<T>(endpoint: string, data?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PUT',
      body: data ? JSON.stringify(data) : undefined,
    })
  }

  async delete<T>(endpoint: string): Promise<T> {
    return this.request<T>(endpoint, { method: 'DELETE' })
  }

  // Special method for SSE streaming
  createEventSource(endpoint: string): EventSource {
    const url = `${this.baseUrl}${endpoint}`
    return new EventSource(url)
  }

  // Health check (different base path)
  async healthCheck(): Promise<unknown> {
    const response = await fetch(`${API_BASE_URL}/api/health`)
    return response.json()
  }
}

export const apiClient = new APIClient()
