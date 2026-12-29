import type { ChannelStatistics, Finding } from '../api/client'

const SHORT: Partial<Record<Finding['level'], string>> = {
  anomaly: 'Anomaly', mixed: 'Mixed', ordinary: 'Ordinary', no_result: 'No result',
}

export const TESTS = [
  { id: 'chi_square', name: 'Chi-square' },
  { id: 'sample_pairs', name: 'Sample pairs' },
] as const

/** One word for the outcome of a test. */
export function outcome(findings: Finding[], id: string) {
  const level = findings.find((finding) => finding.id === id)?.level ?? 'no_result'
  return { level, text: SHORT[level] ?? 'No result' }
}

export const estimate = (value: number | null) => (value === null ? '–' : `${(value * 100).toFixed(1)}%`)

export const planeEstimate = (channel: ChannelStatistics, plane: number) => estimate(channel.plane_pair_estimates[plane] ?? null)
