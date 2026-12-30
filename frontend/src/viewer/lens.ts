import type { DifferenceMode, Quality } from '../api/client'
import { CHANNEL_NAMES, count, percent } from '../ui/format'

export interface Lens {
  channel: 'RGB' | 'R' | 'G' | 'B' | 'A'
  /** Bit 0 to 7, or null for the full value. */
  plane: number | null
}

export const NO_LENS: Lens = { channel: 'RGB', plane: null }

export function describeLens({ channel, plane }: Lens): string | null {
  const name = CHANNEL_NAMES[channel]?.toLowerCase()
  if (channel === 'A' && plane === null) return 'Transparency, from 0 (black, fully transparent) to 255 (white, opaque).'
  if (channel === 'A') return `Bit ${plane} of the transparency channel. White is 1 and black is 0.`
  if (plane === null) return name ? `Brightness of the ${name} channel, from 0 (black) to 255 (white).` : null
  const reading = name
    ? `Bit ${plane} of the ${name} channel. White is 1 and black is 0.`
    : `Bit ${plane} of every channel. Each color shows its own channel, and white means all three are 1.`
  const meaning =
    plane >= 6
      ? 'High bits carry the visible picture.'
      : plane >= 3
        ? 'Middle bits carry shading and fine detail.'
        : 'Low bits often look like noise in photographs. A straight edge between smooth and noisy areas is worth a closer look.'
  return `${reading} ${meaning}`
}

export function describeDifference(mode: DifferenceMode, comparison: Quality | null): string {
  if (!comparison) return 'Comparing the images.'
  if (comparison.identical) return 'The images have identical pixels, so there is nothing to show.'
  if (mode === 'changed') {
    const share = percent(comparison.changed_pixels, comparison.total_pixels)
    return `Orange marks each of the ${count(comparison.changed_pixels)} changed pixels (${share}), however small the change. Zoom in to see single pixels.`
  }
  const factor = Math.floor(255 / comparison.max_difference)
  return `Difference in each channel, multiplied by ${factor}. Black is unchanged. The largest real difference is ${comparison.max_difference} of 255.`
}
