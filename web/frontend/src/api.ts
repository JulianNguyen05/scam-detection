export type Risk = 0 | 1 | 2 | 3
export type Channel = 'call' | 'message'
export type Language = 'vi' | 'en'

export interface TurnResult {
  index: number
  text: string
  risk: Risk
  forecast: boolean
  tactics: { id: string; score: number }[]
}

export interface AnalysisResult {
  model_version: string
  overall_risk: Risk
  first_alert_turn: number | null
  turns: TurnResult[]
}

export interface Health {
  status: string
  model_ready: boolean
  audio_ready: boolean
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null)
    const detail = (body as { detail?: unknown } | null)?.detail
    throw new Error(typeof detail === 'string' ? detail : `Máy chủ báo lỗi ${response.status}`)
  }
  return response.json() as Promise<T>
}

export const getHealth = () => request<Health>('/api/health')

export const analyzeText = (body: { text: string; lang: Language; channel: Channel }) =>
  request<AnalysisResult>('/api/analyze/text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

export const analyzeAudio = (file: File, lang: Language) => {
  const body = new FormData()
  body.append('file', file)
  body.append('lang', lang)
  return request<AnalysisResult>('/api/analyze/audio', { method: 'POST', body })
}
