import type { Settings } from '../api/client'

/** `bits` always equals the number of planes, so a configuration can be described like any settings. */
export interface Configuration extends Settings {
  id: number
  /** Only for a configuration from a file whose seed differs from the shared one. */
  seed?: string
}

export const MAX_PLANES = 4

let next = 1
export function configuration(channels: string, planes: number[], placement: Settings['placement']): Configuration {
  return { id: next++, channels, planes, bits: planes.length, placement }
}

const lowest = (bits: number) => Array.from({ length: bits }, (_, index) => bits - 1 - index)

export const SETS: { name: string; make: () => Configuration[] }[] = [
  {
    name: 'Placement',
    make: () => (['sequential', 'scattered'] as const).map((placement) => configuration('RGB', [0], placement)),
  },
  { name: 'Bit depth', make: () => [1, 2, 3, 4].map((bits) => configuration('RGB', lowest(bits), 'scattered')) },
  { name: 'Channels', make: () => ['RGB', 'R', 'G', 'B'].map((channels) => configuration(channels, [0], 'scattered')) },
  {
    name: 'Single bit planes',
    make: () => [0, 1, 2, 3, 4, 5, 6, 7].map((plane) => configuration('RGB', [plane], 'scattered')),
  },
]

export const keyOf = ({ channels, planes, placement, seed = '' }: Settings & { seed?: string }) =>
  `${channels} ${planes.join('')} ${placement} ${placement === 'scattered' ? seed : ''}`

/** The name of a row: A, B, C and so on. */
export const letter = (index: number) => String.fromCharCode(65 + index)

export const newSeed = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(8)), (byte) => byte.toString(16).padStart(2, '0')).join('')
