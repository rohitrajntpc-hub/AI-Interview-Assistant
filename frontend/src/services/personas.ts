export type PersonaId = 'maya' | 'sofia' | 'alex' | 'daniel'
export type PersonaPreference = PersonaId | 'random'
export type PersonaGender = 'female' | 'male'
export type Persona = {
  id: PersonaId
  name: string
  gender: PersonaGender
  bio: string
  style: 'friendly' | 'formal' | 'strict'
  avatarId: 'orchid' | 'teal' | 'blue' | 'amber'
}

export const personas: Record<PersonaId, Persona> = {
  maya: { id: 'maya', name: 'Maya', gender: 'female', bio: 'Supportive and conversational, with room to explain your thinking.',
    style: 'friendly', avatarId: 'orchid' },
  sofia: { id: 'sofia', name: 'Sofia', gender: 'female', bio: 'Structured and precise, with focused professional questions.',
    style: 'formal', avatarId: 'teal' },
  alex: { id: 'alex', name: 'Alex', gender: 'male', bio: 'Calm and encouraging, with a practical approach to problems.',
    style: 'friendly', avatarId: 'blue' },
  daniel: { id: 'daniel', name: 'Daniel', gender: 'male', bio: 'Direct and challenging, with concise questions about trade-offs.',
    style: 'strict', avatarId: 'amber' },
}
export const defaultPersona = personas.maya

export function isPersonaPreference(value: string): value is PersonaPreference {
  return value === 'random' || Object.hasOwn(personas, value)
}
