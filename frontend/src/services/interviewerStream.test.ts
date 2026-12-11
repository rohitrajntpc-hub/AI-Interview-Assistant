import { expect, it } from 'vitest'
import { consumeReply } from './interviewerStream'

function stream(...parts: string[]) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const part of parts) controller.enqueue(new TextEncoder().encode(part))
      controller.close()
    },
  })
}

it('emits fragmented sentences in order and returns the authoritative interview', async () => {
  const sentences: string[] = []
  const result = await consumeReply(stream(
    'event: working\ndata: {}\n\nevent: sent',
    'ence\ndata: "I’m here."\n',
    '\nevent: sentence\ndata: "Ready?"\n\nevent: complete\ndata: {"id":"saved"}\n\n',
  ), text => sentences.push(text))
  expect(sentences).toEqual(['I’m here.', 'Ready?'])
  expect(result).toEqual({ id: 'saved' })
})

it('rejects interrupted streams and preserves server errors', async () => {
  await expect(consumeReply(stream('event: working\ndata: {}\n\n'), () => {})).rejects.toThrow('closed')
  await expect(consumeReply(stream('event: error\ndata: {"detail":"Question changed"}\n\n'), () => {}))
    .rejects.toThrow('Question changed')
})
