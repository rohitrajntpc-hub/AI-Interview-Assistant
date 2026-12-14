import type { PersonaId } from './personas'

export const roles = ['Python', 'Java', 'C++', 'Full Stack', 'Frontend', 'Backend', 'Data Analyst', 'ML Engineer', 'GenAI Engineer', 'Software Engineer'] as const
export const levels = ['Entry', 'Mid', 'Senior'] as const
export const difficulties = ['Easy', 'Medium', 'Hard'] as const

export type EvaluationSource = "mock" | "openai" | "gemini"

export type Interview = {
  id: string
  role: typeof roles[number]
  level: typeof levels[number]
  difficulty: typeof difficulties[number]
  duration: number
  status: 'ready' | 'active' | 'completed'
  resume_id: string | null
  interviewer_persona_id: PersonaId
  overall: number | null
  source: EvaluationSource | null
  created_at: string
  completed_at: string | null
}

export type DashboardData = {
  source: EvaluationSource
  total: number
  completed: number
  active: number
  average_score: number | null
  recent: Interview[]
  trend: Interview[]
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
}

export const statuses: Record<Interview['status'], string> = { ready: 'Ready', active: 'In progress', completed: 'Completed' }
