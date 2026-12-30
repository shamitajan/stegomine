import { useEffect, useState } from 'react'
import { api, type PixelBlock } from '../api/client'

export interface Position {
  x: number
  y: number
}

const SIZE = 64
const blocks = new Map<string, PixelBlock>()

/** Exact stored values of one pixel: red, green, blue and, if the image has it, transparency. Read from the service in small blocks. */
export function usePixel(imageId: string | undefined, position: Position | null): number[] | null {
  const left = position ? Math.floor(position.x / SIZE) * SIZE : 0
  const top = position ? Math.floor(position.y / SIZE) * SIZE : 0
  const key = imageId && position ? `${imageId} ${left} ${top}` : null
  const [, setLoaded] = useState<string | null>(null)

  useEffect(() => {
    if (!key || !imageId || blocks.has(key)) return
    let current = true
    // Wait for the pointer to rest, so moving across a large image does not flood the service.
    const timer = setTimeout(() => {
      api.pixels(imageId, left, top, SIZE).then(
        (block) => {
          if (blocks.size > 200) blocks.clear()
          blocks.set(key, block)
          if (current) setLoaded(key)
        },
        () => {},
      )
    }, 60)
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [key, imageId, left, top])

  if (!key || !position) return null
  const block = blocks.get(key)
  const color = block?.rows[position.y - top]?.[position.x - left]
  const alpha = block?.alpha?.[position.y - top]?.[position.x - left]
  return color ? [...color, ...(alpha === undefined ? [] : [alpha])] : null
}
