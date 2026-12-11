import axios from 'axios'
import { api } from './api'

class InterviewError extends Error {}

export async function consumeReply<T>(body: ReadableStream<Uint8Array>, onSentence: (text: string) => void): Promise<T> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let pending = ''
  try {
    for (;;) {
      const part = await reader.read()
      if (part.done) throw new Error('The reply stream closed before the interview was updated.')
      pending += decoder.decode(part.value, { stream: true })
      let boundary = pending.indexOf('\n\n')
      while (boundary !== -1) {
        const frame = pending.slice(0, boundary)
        pending = pending.slice(boundary + 2)
        const name = frame.split('\n').find(line => line.startsWith('event: '))?.slice(7)
        const data = frame.split('\n').find(line => line.startsWith('data: '))?.slice(6)
        if (data && name === 'sentence') onSentence(JSON.parse(data))
        if (data && name === 'complete') return JSON.parse(data)
        if (data && name === 'error') throw new InterviewError(JSON.parse(data).detail)
        boundary = pending.indexOf('\n\n')
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}

export async function sendInterviewAnswer<T>(path: string, payload: Record<string, unknown>, signal: AbortSignal,
                                             onText: (text: string) => void): Promise<T> {
  if (typeof ReadableStream !== 'undefined' && typeof fetch !== 'undefined') {
    let text = ''
    try {
      const response = await api.post<ReadableStream<Uint8Array>>(path, payload, {
        adapter: 'fetch', responseType: 'stream', headers: { Accept: 'text/event-stream' }, signal,
      })
      const contentType = String(response.headers['content-type'])
      if (contentType.includes('text/event-stream')) {
        return await consumeReply<T>(response.data, sentence => {
          text = [text, sentence].filter(Boolean).join(' ')
          onText(text)
        })
      }
      if (contentType.includes('application/json')) return await new Response(response.data).json() as T
    } catch (error) {
      if (signal.aborted || error instanceof InterviewError) throw error
      if (axios.isAxiosError(error) && error.response && ![406, 415].includes(error.response.status)) {
        const data = error.response.data
        if (data instanceof ReadableStream) {
          error.response.data = await new Response(data).json().catch(() => undefined)
        }
        throw error
      }
    }
  }
  onText('')
  return (await api.post<T>(path, payload, { signal })).data
}
