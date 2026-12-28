import { ImagePlus, LoaderCircle, X } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import { bytes, count } from '../ui/format'
import { Problem } from '../ui/controls'
import type { Case, Slot } from '../workspace/useCase'

const COPY = {
  original: { title: 'Original image', empty: 'Open the image to hide data in' },
  suspect: { title: 'Stego or suspected image', empty: 'Open an image to examine' },
}

export function ImageSlot({ slot, state }: { slot: Slot; state: Case }) {
  const [over, setOver] = useState(false)
  const image = state.images[slot]?.image
  const busy = state.task === `upload-${slot}`
  const { title, empty } = COPY[slot]

  const accept = (files: FileList | null) => {
    const file = files?.[0]
    if (file && !state.task) void state.upload(slot, file)
  }

  return (
    <div className="space-y-2">
      <div className="text-muted">{title}</div>
      <div
        onDragOver={(event) => {
          event.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => {
          event.preventDefault()
          setOver(false)
          accept(event.dataTransfer.files)
        }}
        className={`flex items-center rounded border ${over ? 'border-ore bg-ore/10' : 'border-line-strong/60 bg-ground'}`}
      >
        <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 rounded p-2 hover:bg-raised has-focus-visible:outline-2 has-focus-visible:outline-ore">
          {busy ? (
            <LoaderCircle aria-hidden className="m-3 size-5 animate-spin text-muted" />
          ) : image ? (
            <img src={api.fileUrl(image.id)} alt="" className="checkerboard size-11 rounded-sm object-cover" />
          ) : (
            <ImagePlus aria-hidden className="m-3 size-5 text-muted" />
          )}
          <span className="min-w-0">
            <span className="block truncate">{busy ? 'Checking the image' : (image?.filename ?? empty)}</span>
            <span className="block text-xs text-muted">
              {image
                ? `${count(image.width)} × ${count(image.height)}, ${bytes(image.file_bytes)}`
                : 'PNG, drop it here or browse'}
            </span>
          </span>
          <input
            type="file"
            accept="image/png,.png"
            aria-label={title}
            className="sr-only"
            disabled={state.task !== null}
            onChange={(event) => {
              accept(event.target.files)
              event.target.value = ''
            }}
          />
        </label>
        {image && (
          <button
            type="button"
            aria-label={`Close ${image.filename}`}
            className="mr-1 rounded p-1.5 text-muted hover:bg-raised hover:text-ink"
            disabled={state.task !== null}
            onClick={() => state.close(slot)}
          >
            <X aria-hidden className="size-4" />
          </button>
        )}
      </div>
      {state.problem?.task === `upload-${slot}` && <Problem>{state.problem.message}</Problem>}
    </div>
  )
}
