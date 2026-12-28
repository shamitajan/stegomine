import { ImagePlus, LoaderCircle, Lock, LockOpen, ShieldQuestion, X } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import { bytes, count } from '../ui/format'
import { Problem } from '../ui/controls'
import type { Case, Evidence, Slot } from '../workspace/useCase'

const COPY = {
  original: { title: 'Original image', empty: 'Open the image to hide data in' },
  suspect: { title: 'Stego or suspected image', empty: 'Open an image to examine' },
}

export function ImageSlot({ slot, state }: { slot: Slot; state: Case }) {
  const [over, setOver] = useState(false)
  const evidence = state.images[slot]
  const image = evidence?.image
  const busy = state.task === `upload-${slot}`
  const { title, empty } = COPY[slot]
  const heading =
    slot === 'original' || !evidence
      ? title
      : image?.embed
        ? 'Stego image, created here'
        : evidence.detection.status === 'found'
          ? 'Stego image'
          : 'Suspected image'

  const accept = (files: FileList | null) => {
    const file = files?.[0]
    if (file && !state.task) void state.upload(slot, file)
  }

  return (
    <div className="space-y-2">
      <div className="text-muted">{heading}</div>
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
            {evidence && !busy && <PayloadStatus evidence={evidence} />}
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

/** Whether this image holds a payload and whether it is encrypted, visible at all times. */
function PayloadStatus({ evidence: { detection } }: { evidence: Evidence }) {
  const [first] = detection.payloads
  if (!first) {
    const text = {
      found: '',
      none: 'No STEGOMINE payload',
      damaged: 'Damaged STEGOMINE payload',
      unsupported: 'Payload from another version',
    }[detection.status]
    return (
      <span className={`flex items-center gap-1.5 text-xs ${detection.status === 'none' ? 'text-muted' : 'text-ore'}`}>
        {detection.status !== 'none' && <ShieldQuestion aria-hidden className="size-3.5 shrink-0" />}
        {text}
      </span>
    )
  }
  const encrypted = detection.payloads.every((payload) => payload.encrypted)
  const Icon = encrypted ? Lock : LockOpen
  const many = detection.payloads.length > 1
  return (
    <span className="flex items-center gap-1.5 text-xs text-ore">
      <Icon aria-hidden className="size-3.5 shrink-0" />
      {many
        ? `${detection.payloads.length} payloads`
        : `${encrypted ? 'Encrypted' : 'Unencrypted'} ${first.payload_type === 'text' ? 'message' : 'file'}`}
    </span>
  )
}
