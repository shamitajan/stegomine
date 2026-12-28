import { useEffect, useState } from 'react'
import { api, type Quality } from '../api/client'
import { comparisonBlocker, type Case } from './useCase'

/** Figures for the two open images. Hiding a payload already calculated them for its own pair. */
export function useComparison(images: Case['images'], wanted: boolean): Quality | null {
  const originalId = images.original?.image.id
  const suspect = images.suspect?.image
  const suspectId = suspect?.id
  const known = suspect?.embed && suspect.embed.source_id === originalId ? suspect.embed.quality : null
  const needed = wanted && !known && !comparisonBlocker(images)
  const key = `${originalId} ${suspectId}`
  const [result, setResult] = useState<{ key: string; quality: Quality } | null>(null)

  useEffect(() => {
    if (!needed || !originalId || !suspectId) return
    const abort = new AbortController()
    api.compare(originalId, suspectId, abort.signal).then(
      (quality) => setResult({ key, quality }),
      () => {}, // The difference view reports a missing image with a message.
    )
    return () => abort.abort()
  }, [needed, originalId, suspectId, key])

  if (known) return known
  return result?.key === key ? result.quality : null
}
