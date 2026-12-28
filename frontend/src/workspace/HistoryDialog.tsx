import { Trash2, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, type ImageInfo } from '../api/client'
import { Button, Problem } from '../ui/controls'
import { bytes } from '../ui/format'
import type { Case, Slot } from './useCase'

export function HistoryDialog({
  state,
  onClose,
  onOpened,
}: {
  state: Case
  onClose: () => void
  onOpened: (slot: Slot) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [items, setItems] = useState<ImageInfo[] | null>(null)
  const [problem, setProblem] = useState<string | null>(null)

  const attempt = useCallback(async (action: () => Promise<void>) => {
    try {
      await action()
    } catch (error) {
      setProblem(error instanceof ApiError ? error.message : 'Something went wrong. Try again.')
    }
  }, [])
  const refresh = useCallback(async () => setItems(await api.list()), [])

  useEffect(() => {
    dialog.current?.showModal()
    void attempt(refresh)
  }, [attempt, refresh])

  const open = async (slot: Slot, image: ImageInfo) => {
    if (await state.open(slot, image)) onOpened(slot)
    onClose()
  }

  return (
    <dialog
      ref={dialog}
      aria-label="Session history"
      onClose={onClose}
      className="m-auto w-[min(680px,calc(100vw-2rem))] rounded-lg border border-line-strong/60 bg-panel p-0 text-ink backdrop:bg-black/60"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 className="font-semibold">Session history</h2>
        <button type="button" aria-label="Close history" className="rounded p-1 hover:bg-raised" onClick={() => dialog.current?.close()}>
          <X aria-hidden className="size-4" />
        </button>
      </div>
      <div className="max-h-[60vh] space-y-3 overflow-y-auto p-4">
        <p className="text-xs text-muted">
          Images stay in memory until the service stops, or for an hour after their last use.
        </p>
        {problem && <Problem>{problem}</Problem>}
        {items?.length === 0 && <p className="text-muted">No images in this session yet.</p>}
        <ul className="divide-y divide-line">
          {items?.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-3 py-2.5">
              <img src={api.fileUrl(item.id)} alt="" className="checkerboard size-11 rounded-sm object-cover" />
              <div className="min-w-40 flex-1">
                <div className="truncate">{item.filename}</div>
                <div className="text-xs text-muted">
                  {new Date(item.created_at).toLocaleTimeString()}, {bytes(item.file_bytes)},{' '}
                  {item.embed ? 'created here' : 'opened'}
                </div>
              </div>
              <Button disabled={state.task !== null} onClick={() => void open('original', item)}>
                Use as original
              </Button>
              <Button disabled={state.task !== null} onClick={() => void open('suspect', item)}>
                Examine
              </Button>
              <button
                type="button"
                aria-label={`Remove ${item.filename}`}
                className="rounded p-2 text-muted hover:bg-raised hover:text-bad"
                onClick={() =>
                  void attempt(async () => {
                    await api.remove(item.id)
                    state.forget(item.id)
                    await refresh()
                  })
                }
              >
                <Trash2 aria-hidden className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      </div>
    </dialog>
  )
}
