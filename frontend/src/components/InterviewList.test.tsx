import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import { InterviewList } from './InterviewList'
import type { Interview } from '../services/interviews'

const interview: Interview = {
  id: 'abc', role: 'Python', level: 'Entry', difficulty: 'Medium', duration: 15,
  status: 'completed', resume_id: null, interviewer_persona_id: 'maya', overall: 7.1, created_at: '2026-02-01T09:00:00Z',
  completed_at: '2026-02-01T09:10:00Z', source: 'mock',
}

it('labels demo scores and links completed interviews to feedback and retry', () => {
  render(<MemoryRouter><InterviewList interviews={[interview]} /></MemoryRouter>)
  expect(screen.getByText('Demo mode – not real AI evaluation')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'View report' }).getAttribute('href')).toBe('/reports/abc')
  expect(screen.getByRole('link', { name: 'Retry Python' }).getAttribute('href')).toBe('/interviews/new?retry=abc')
})

it('offers to resume an active interview', () => {
  render(<MemoryRouter><InterviewList interviews={[{ ...interview, status: 'active', overall: null }]} /></MemoryRouter>)
  expect(screen.getByRole('link', { name: 'Resume' }).getAttribute('href')).toBe('/interview/abc')
})
