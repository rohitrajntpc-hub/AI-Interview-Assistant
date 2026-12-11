import { useCallback, useEffect, useRef } from 'react'
import { useBeforeUnload, useBlocker } from 'react-router-dom'

export function DraftGuard({ dirty }: { dirty: boolean }) {
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    dirty && (currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search))
  const dialog = useRef<HTMLDialogElement>(null)
  const blocked = blocker.state === 'blocked'

  useBeforeUnload(useCallback(event => {
    if (dirty) { event.preventDefault(); event.returnValue = '' }
  }, [dirty]))

  useEffect(() => {
    const element = dialog.current
    if (!blocked || !element) return
    element.showModal()
    return () => element.close()
  }, [blocked])

  if (blocker.state !== 'blocked') return null
  return <dialog ref={dialog} className="card draft-dialog" role="alertdialog"
    aria-labelledby="draft-title" aria-describedby="draft-description"
    onCancel={event => { event.preventDefault(); blocker.reset() }}>
    <h2 id="draft-title">Leave this interview?</h2>
    <p id="draft-description">Your current answer hasn’t been sent.</p>
    <div className="button-row">
      <button type="button" className="button secondary" onClick={() => blocker.reset()}>Keep editing</button>
      <button type="button" className="button danger" onClick={() => blocker.proceed()}>Discard answer</button>
    </div>
  </dialog>
}
