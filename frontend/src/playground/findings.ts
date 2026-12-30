import type { ChannelStatistics, Finding } from '../api/client'

const SHORT: Partial<Record<Finding['level'], string>> = {
  anomaly: 'Anomaly', mixed: 'Mixed', ordinary: 'Ordinary', no_result: 'No result',
}

export const TESTS = [
  { id: 'replaced_bits', name: 'Replaced bits' },
  { id: 'data_in_order', name: 'In order' },
  { id: 'chi_square', name: 'Chi-square' },
  { id: 'sample_pairs', name: 'Sample pairs' },
  { id: 'impossible_colors', name: 'JPEG colors' },
] as const

/** One word for the outcome of a test. */
export function outcome(findings: Finding[], id: string) {
  const level = findings.find((finding) => finding.id === id)?.level ?? 'no_result'
  return { level, text: SHORT[level] ?? 'No result' }
}

export const estimate = (value: number | null) => (value === null ? '–' : `${(value * 100).toFixed(1)}%`)

export const planeEstimate = (channel: ChannelStatistics, plane: number) =>
  estimate(shown(channel.weighted.planes[plane]?.estimate ?? null))

/** Planes with an estimate. The check of JPEG colors covers all planes. */
export const EXAMINED = [0, 1, 2, 3, 4, 5]
/** Estimates can fall slightly outside 0 to 100%. */
const shown = (value: number | null) => (value === null ? null : Math.min(1, Math.max(0, value)))

/** The highest estimate of replaced bits over all channels and examined planes, in percent. */
export function highestEstimate(channels: ChannelStatistics[]) {
  const values = channels.flatMap((item) => item.weighted.planes.flatMap((plane) => shown(plane.estimate) ?? []))
  return values.length ? Math.max(...values) * 100 : null
}
