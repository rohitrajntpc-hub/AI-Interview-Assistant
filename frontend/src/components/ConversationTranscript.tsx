import { useEffect, useRef } from 'react'

export type ConversationTurn = {
  id: string
  speaker: 'candidate' | 'interviewer'
  text?: string | null
  spoken_text?: string | null
  kind: string
  created_at: string
  question_id?: string | null
}

const clock = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })

export function ConversationTranscript({ turns, name }: { turns: ConversationTurn[]; name: string }) {
  const scroller = useRef<HTMLOListElement>(null)
  const latest = turns.at(-1)
  useEffect(() => {
    if (scroller.current) scroller.current.scrollTop = scroller.current.scrollHeight
  }, [latest?.id])
  if (!latest) return null
  return <section className="conversation" aria-label="Interview transcript">
    <h3>Conversation</h3>
    <ol ref={scroller} tabIndex={0} aria-label="Conversation history">
      {turns.map(turn => <li key={turn.id} className={'chat-turn chat-' + turn.speaker}>
        <div><strong>{turn.speaker === 'candidate' ? 'You' : name}</strong>
          <time dateTime={turn.created_at}>{clock.format(new Date(turn.created_at))}</time></div>
        <p>{turn.spoken_text ?? turn.text}</p>
      </li>)}
    </ol>
    <div className="sr-only" aria-live="polite" aria-atomic="true">{latest.spoken_text}</div>
  </section>
}
