import { CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { AXIS, GRID, TOOLTIP } from '../analysis/StatisticsPanel'
import type { ChannelStatistics } from '../api/client'
import { describeSettings } from '../ui/format'
import { letter } from './configurations'
import type { Run } from './useExperiment'

const COLOR = '#e8a33d'

/** The highest estimate of the three channels for the lowest bit, in percent. */
const highest = (channels: ChannelStatistics[]) => {
  const values = channels.flatMap((item) => item.sample_pair_estimate ?? [])
  return values.length ? Math.max(...values) * 100 : null
}

/** Round axis marks that cover all values. */
function marks(from: number, to: number) {
  const step = [2, 5, 10, 20].find((size) => (to - from) / size <= 6) ?? 25
  const first = Math.floor(from / step)
  return Array.from({ length: Math.ceil(to / step) - first + 1 }, (_, index) => (first + index) * step)
}

interface Point {
  index: number
  name: string
  label: string
  estimate: number
  psnr: number
  seen: boolean
  selected: boolean
}

export default function ResultsChart({ run, onSelect }: { run: Run; onSelect: (index: number) => void }) {
  const points: Point[] = run.rows.flatMap((row, index) => {
    if (row.status !== 'done') return []
    const estimate = highest(row.trial.channels)
    const { psnr } = row.trial.quality
    if (estimate === null || psnr === null) return []
    return [{
      index, estimate, psnr, name: letter(index), label: describeSettings(row.configuration),
      seen: row.configuration.planes.includes(0), selected: run.selected === index,
    }]
  })
  const original = run.experiment && highest(run.experiment.channels)
  if (!points.length) return <p className="px-3 text-muted">There are no finished results with both figures yet.</p>
  const across = marks(0, Math.max(10, original ?? 0, ...points.map((point) => point.estimate)))
  const up = marks(Math.min(...points.map((point) => point.psnr)) - 1, Math.max(...points.map((point) => point.psnr)) + 1)
  const width = across.at(-1)!
  const height = up.at(-1)! - up[0]!
  /** Labels go to the left where another point is close on the right. */
  const crowded = (point: Point) =>
    points.some((other) => {
      const gap = other.estimate - point.estimate
      return other !== point && gap >= 0 && gap < width * 0.05 && Math.abs(other.psnr - point.psnr) < height * 0.12
    })
  return (
    <figure className="flex h-full flex-col px-3">
      <figcaption className="pb-1 text-xs text-muted">
        Higher: smaller change to the image. Further right: more replaced values estimated in the lowest bit.
        {points.some((point) => !point.seen) && ' Hollow points hide data in other planes, which this estimate does not read.'}
      </figcaption>
      <div className="min-h-0 flex-1">
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 14, right: 28, bottom: 14, left: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis
              {...AXIS}
              type="number"
              dataKey="estimate"
              name="Highest sample pair estimate"
              domain={[0, width]}
              ticks={across}
              tickFormatter={(value) => `${value}%`}
              height={30}
              label={{ value: 'Highest sample pair estimate', position: 'insideBottom', offset: -4, fill: '#a3abb2', fontSize: 11 }}
            />
            <YAxis
              {...AXIS}
              type="number"
              dataKey="psnr"
              name="PSNR"
              domain={[up[0]!, up.at(-1)!]}
              ticks={up}
              width={48}
              label={{ value: 'PSNR, dB', angle: -90, position: 'insideLeft', offset: 10, fill: '#a3abb2', fontSize: 11, style: { textAnchor: 'middle' } }}
            />
            {original != null && (
              <ReferenceLine
                x={original}
                stroke="#a3abb2"
                strokeDasharray="6 4"
                label={{ value: 'Original', position: 'top', fill: '#a3abb2', fontSize: 11 }}
              />
            )}
            <Tooltip {...TOOLTIP} cursor={false} content={<PointTooltip />} />
            <Scatter
              data={points}
              isAnimationActive={false}
              shape={(props: { cx?: number; cy?: number; payload?: Point }) => (
                <Mark {...props} left={props.payload ? crowded(props.payload) : false} onSelect={onSelect} />
              )}
            />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </figure>
  )
}

function Mark({ cx = 0, cy = 0, payload, left, onSelect }: { cx?: number; cy?: number; payload?: Point; left: boolean; onSelect: (index: number) => void }) {
  if (!payload) return <g />
  return (
    <g className="cursor-pointer" data-testid={`point-${payload.name}`} onClick={() => onSelect(payload.index)}>
      <circle cx={cx} cy={cy} r={12} fill="transparent" />
      {payload.selected && <circle cx={cx} cy={cy} r={9} fill="none" stroke="#e9ebec" strokeWidth={1.5} />}
      <circle cx={cx} cy={cy} r={5} fill={payload.seen ? COLOR : '#15181b'} stroke={payload.seen ? '#15181b' : COLOR} strokeWidth={2} />
      <text x={cx + (left ? -13 : 13)} y={cy + 4} textAnchor={left ? 'end' : 'start'} fill="#e9ebec" fontSize={12}>{payload.name}</text>
    </g>
  )
}

function PointTooltip({ active, payload }: { active?: boolean; payload?: readonly { payload?: Point }[] }) {
  const point = payload?.[0]?.payload
  if (!active || !point) return null
  return (
    <div style={TOOLTIP.contentStyle}>
      <div>{point.name}: {point.label}</div>
      <div className="text-muted">PSNR {point.psnr.toFixed(2)} dB, estimate {point.estimate.toFixed(1)}%</div>
    </div>
  )
}
