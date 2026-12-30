import type { Settings } from '../api/client'

const number = new Intl.NumberFormat('en-US')

export const count = (value: number) => number.format(value)

export function bytes(value: number): string {
  if (value < 1024) return `${count(value)} ${value === 1 ? 'byte' : 'bytes'}`
  if (value < 1024 ** 2) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / 1024 ** 2).toFixed(2)} MB`
}

export function percent(part: number, whole: number): string {
  if (whole === 0) return '0%'
  const value = (part / whole) * 100
  if (value === 0) return '0%'
  return value < 0.01 ? '<0.01%' : `${value.toFixed(value < 10 ? 2 : 1)}%`
}

export const CHANNEL_NAMES: Record<string, string> = { R: 'Red', G: 'Green', B: 'Blue', A: 'Alpha' }

export function describeSettings({ channels, bits, planes, placement }: Settings): string {
  const lowest = planes[0] === bits - 1
  const where = lowest
    ? `${bits} ${bits === 1 ? 'bit' : 'bits'}`
    : `${bits === 1 ? 'plane' : 'planes'} ${planes.join(', ')}`
  return `${channels}, ${where}, ${placement}`
}
