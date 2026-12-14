import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import sample from '../demo/sample-report.json'
import { ReportContent, type ReportData } from './Report'

it('shows the linked prior attempt and changes on comparable metrics only', () => {
  const report = {
    ...sample,
    previous_attempt: {
      id: 'previous', completed_at: '2026-12-13T10:00:00Z', overall: 6,
      metrics: { technical: 7.1, communication: 7, problem_solving: null, confidence: 9 },
    },
  } as ReportData
  render(<MemoryRouter><ReportContent report={report} /></MemoryRouter>)
  const comparison = screen.getByRole('region', { name: 'Compare with last attempt' })
  const view = within(comparison)
  expect(view.getByRole('link').getAttribute('href')).toBe('/reports/previous')
  expect(view.getByText('+0.5')).toBeTruthy()
  expect(view.getByText('-0.1')).toBeTruthy()
  expect(view.getByText('0.0')).toBeTruthy()
  expect(view.queryByText('Problem Solving')).toBeNull()
  expect(view.queryByText('Confidence')).toBeNull()
})
