import type { AxiosAdapter } from 'axios'
import { expect, it, vi } from 'vitest'

const { apiAdapter, finishRefresh } = vi.hoisted(() => {
  let finish = () => {}
  const refreshGate = new Promise<void>(resolve => { finish = resolve })
  const apiAdapter: AxiosAdapter = async config => {
    if (config.url === '/auth/refresh') await refreshGate
    return {
      config, headers: {}, status: 200, statusText: 'OK',
      data: config.url === '/auth/refresh' ? { access_token: 'late-refresh', user: { id: 'previous' } } :
        { authorization: config.headers.get('Authorization') ?? null },
    }
  }
  return { apiAdapter, finishRefresh: finish }
})

vi.mock('axios', async importOriginal => {
  const original = await importOriginal<typeof import('axios')>()
  const create = original.default.create.bind(original.default)
  return { ...original, default: Object.assign(original.default, { create: () => create({ adapter: apiAdapter }) }) }
})

it('does not restore a stale access token after logout', async () => {
  const { api, refresh, signOut } = await import('./api')
  const rotating = refresh()
  const signingOut = signOut()
  await new Promise(resolve => setTimeout(resolve, 0))
  finishRefresh()
  await Promise.allSettled([rotating, signingOut])
  expect((await api.get('/protected')).data.authorization).toBeNull()
})
