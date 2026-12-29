import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Configuration } from './configurations'

/** Exact capacity in bytes for each combination of channel count and bit count in the list. */
export function useCapacities(imageId: string | undefined, configurations: Configuration[], filename: string) {
  const wanted = [...new Set(configurations.map(({ channels, bits }) => `${channels} ${bits}`))].sort().join()
  const key = JSON.stringify([imageId, wanted, filename])
  const [result, setResult] = useState<{ key: string; sizes: Record<string, number> } | null>(null)

  useEffect(() => {
    if (!imageId || !wanted) return
    const abort = new AbortController()
    Promise.all(
      wanted.split(',').map(async (item) => {
        const [channels, bits] = item.split(' ') as [string, string]
        const options = { channels, bits: Number(bits), encrypt: false, filename }
        return [item, (await api.capacity(imageId, options, abort.signal)).maximum_bytes] as const
      }),
    ).then(
      (sizes) => setResult({ key, sizes: Object.fromEntries(sizes) }),
      () => {}, // Running reports the same problem with a message.
    )
    return () => abort.abort()
  }, [imageId, wanted, filename, key])

  // The previous sizes stay correct for the same image and name while new ones load.
  const sizes = result && JSON.parse(result.key)[0] === imageId && JSON.parse(result.key)[2] === filename ? result.sizes : {}
  return ({ channels, bits }: Configuration): number | undefined => sizes[`${channels} ${bits}`]
}
