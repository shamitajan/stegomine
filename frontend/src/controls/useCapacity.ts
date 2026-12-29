import { useEffect, useState } from 'react'
import { api, type Capacity } from '../api/client'

export interface HideDraft {
  kind: 'text' | 'file'
  text: string
  file: File | null
  channels: string
  bits: number
  placement: 'sequential' | 'scattered'
  encrypt: boolean
  password: string
}

export const EMPTY_DRAFT: HideDraft = {
  kind: 'text', text: '', file: null, channels: 'RGB', bits: 1, placement: 'sequential', encrypt: true, password: '',
}

const encoder = new TextEncoder()

export const payloadBytes = (draft: { kind: string; text: string; file: File | null }) =>
  draft.kind === 'text' ? encoder.encode(draft.text).length : (draft.file?.size ?? 0)

/** Exact capacity from the engine for the current image and settings. */
export function useCapacity(imageId: string | undefined, draft: HideDraft): Capacity | null {
  const { channels, bits, encrypt } = draft
  const filename = draft.kind === 'file' ? (draft.file?.name ?? '') : ''
  const key = JSON.stringify([imageId, channels, bits, encrypt, filename])
  const [result, setResult] = useState<{ key: string; capacity: Capacity } | null>(null)

  useEffect(() => {
    if (!imageId) return
    const abort = new AbortController()
    api.capacity(imageId, { channels, bits, encrypt, filename }, abort.signal).then(
      (capacity) => setResult({ key, capacity }),
      () => {}, // Hiding reports the same problem with a message.
    )
    return () => abort.abort()
  }, [imageId, channels, bits, encrypt, filename, key])

  return result?.key === key ? result.capacity : null
}
