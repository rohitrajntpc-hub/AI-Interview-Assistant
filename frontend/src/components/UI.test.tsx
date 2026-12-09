import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { DemoBadge, Empty, ErrorBox } from './UI'

it('identifies demo scoring', () => {
  render(<DemoBadge />)
  expect(screen.getByText('Demo mode – not real AI evaluation')).toBeTruthy()
})

it('offers recovery after a request fails', () => {
  const retry = vi.fn()
  render(<ErrorBox message="Unavailable" retry={retry} />)
  fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
  expect(retry).toHaveBeenCalledOnce()
})

it('links an empty state to the next action', () => {
  render(<MemoryRouter><Empty title="No sessions" detail="Start a practice session." action="Start" to="/interviews/new" /></MemoryRouter>)
  expect(screen.getByRole('link', { name: 'Start' }).getAttribute('href')).toBe('/interviews/new')
})
