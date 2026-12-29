import { Histograms } from '../analysis/StatisticsPanel'
import type { ChannelStatistics } from '../api/client'

export default function HistogramChange({
  before,
  after,
  name,
}: {
  before: ChannelStatistics[]
  after: ChannelStatistics[]
  name: string
}) {
  return (
    <div className="flex h-full flex-col px-3">
      <p className="pb-1 text-xs text-muted">
        Filled: result {name}. White line: original image. Replacing the lowest bit makes pairs of neighboring values
        more equal.
      </p>
      <div className="min-h-0 flex-1">
        <Histograms channels={after} before={before} />
      </div>
    </div>
  )
}
