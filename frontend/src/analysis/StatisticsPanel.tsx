import { ChevronDown, ChevronUp } from 'lucide-react'
import { useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ChannelStatistics } from '../api/client'
import { Segmented } from '../ui/controls'
import { CHANNEL_NAMES, count } from '../ui/format'

type Tab = 'histogram' | 'planes' | 'chi'

// Checked for contrast on the panel color. The dashes tell the lines apart without color.
const STYLES = {
  R: { color: '#e5675c', dash: undefined },
  G: { color: '#3f9e63', dash: '9 4' },
  B: { color: '#5b8def', dash: '2 4' },
}
export const GRID = { stroke: '#2b3035' }
const TICK = { fill: '#a3abb2', fontSize: 11 }
export const AXIS = { stroke: '#6c757d', tick: TICK, tickLine: false } as const
export const TOOLTIP = {
  contentStyle: { background: '#1e2226', border: '1px solid #6c757d', borderRadius: 4, padding: '6px 10px' },
  itemStyle: { color: '#e9ebec', padding: 0 },
  labelStyle: { color: '#a3abb2' },
  isAnimationActive: false,
} as const
const compact = new Intl.NumberFormat('en-US', { notation: 'compact' })
const share = (value: number) => `${(value * 100).toFixed(1)}%`

export default function StatisticsPanel({
  name,
  channels,
  onPlane,
}: {
  name: string
  channels: ChannelStatistics[]
  onPlane: (plane: number) => void
}) {
  const [tab, setTab] = useState<Tab>('histogram')
  const [open, setOpen] = useState(true)
  const Toggle = open ? ChevronDown : ChevronUp
  return (
    <section aria-label="Statistics" className="shrink-0 border-t border-line bg-panel">
      <div className="flex items-center gap-3 px-3 py-2">
        <h2 className="min-w-0 truncate text-[13px] font-semibold max-sm:sr-only">Statistics of {name}</h2>
        <div className="ml-auto min-w-0 overflow-x-auto">
          <Segmented
            label="Statistic"
            value={tab}
            options={[
              { value: 'histogram', label: 'Histograms' },
              { value: 'planes', label: 'Bit planes' },
              { value: 'chi', label: 'Chi-square' },
            ]}
            onChange={(next) => {
              setTab(next)
              setOpen(true)
            }}
          />
        </div>
        <button
          type="button"
          aria-expanded={open}
          aria-label={open ? 'Collapse statistics' : 'Expand statistics'}
          onClick={() => setOpen(!open)}
          className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink"
        >
          <Toggle aria-hidden className="size-4" />
        </button>
      </div>
      {open && (
        <div className="h-60 overflow-y-auto px-3 pb-3 max-lg:h-48">
          {tab === 'histogram' && <Histograms channels={channels} />}
          {tab === 'planes' && <Planes channels={channels} onPlane={onPlane} />}
          {tab === 'chi' && <ChiSquare channels={channels} />}
        </div>
      )}
    </section>
  )
}

/** With `before`, the original is drawn as a gray line over the measured image. */
export function Histograms({ channels, before }: { channels: ChannelStatistics[]; before?: ChannelStatistics[] }) {
  // One scale for all three, so their heights can be compared.
  const top = Math.max(...[...channels, ...(before ?? [])].flatMap((item) => item.histogram))
  return (
    <div className="grid h-full gap-4 sm:grid-cols-3">
      {channels.map((item, index) => {
        const original = before?.[index]!.histogram
        const label = CHANNEL_NAMES[item.channel]!
        return (
          <figure key={item.channel} className="flex min-h-40 min-w-0 flex-col">
            <figcaption className="flex items-center gap-2 pb-1">
              <Swatch channel={item.channel} />
              {label}
              <span className="ml-auto text-xs text-muted">pixels per value</span>
            </figcaption>
            <div className="min-h-0 flex-1">
              <ResponsiveContainer>
                <AreaChart data={item.histogram.map((pixels, value) => ({ value, pixels, original: original?.[value] }))} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                  <CartesianGrid {...GRID} vertical={false} />
                  <XAxis {...AXIS} dataKey="value" type="number" domain={[0, 255]} ticks={[0, 64, 128, 192, 255]} height={18} />
                  <YAxis {...AXIS} axisLine={false} domain={[0, top]} width={36} tickCount={4} tickFormatter={compact.format} />
                  <Tooltip
                    {...TOOLTIP}
                    labelFormatter={(value) => `${label} value ${value}`}
                    formatter={(value, key) => [count(Number(value)), !before ? 'Pixels' : key === 'original' ? 'Original' : 'With hidden data']}
                  />
                  <Area
                    type="step"
                    dataKey="pixels"
                    stroke={STYLES[item.channel].color}
                    fill={STYLES[item.channel].color}
                    fillOpacity={0.35}
                    strokeWidth={1}
                    isAnimationActive={false}
                  />
                  {before && (
                    <Area type="step" dataKey="original" stroke="#e9ebec" fill="none" strokeWidth={1} isAnimationActive={false} />
                  )}
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </figure>
        )
      })}
    </div>
  )
}

function ChannelLines({ channels }: { channels: ChannelStatistics[] }) {
  return channels.map(({ channel }) => (
    <Line
      key={channel}
      dataKey={channel}
      name={CHANNEL_NAMES[channel]}
      stroke={STYLES[channel].color}
      strokeDasharray={STYLES[channel].dash}
      strokeWidth={2}
      dot={false}
      isAnimationActive={false}
    />
  ))
}

const legendText = (value: string) => <span className="text-ink">{value}</span>

function Planes({ channels, onPlane }: { channels: ChannelStatistics[]; onPlane: (plane: number) => void }) {
  const planes = [7, 6, 5, 4, 3, 2, 1, 0]
  const data = planes.map((plane) => ({
    plane,
    ...Object.fromEntries(channels.map((item) => [item.channel, item.planes[plane]!.transitions])),
  }))
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <figure className="flex h-56 min-w-0 flex-col max-lg:h-44">
        <figcaption className="pb-1 text-xs text-muted">
          Neighboring pixels whose bits differ. Random bits differ about half the time.
        </figcaption>
        <div className="min-h-0 flex-1">
          <ResponsiveContainer>
            <LineChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid {...GRID} vertical={false} />
              <XAxis {...AXIS} dataKey="plane" tickFormatter={(plane) => `Bit ${plane}`} height={18} />
              <YAxis {...AXIS} axisLine={false} domain={[0, (top: number) => Math.max(0.6, top)]} width={40} tickFormatter={(value) => `${Math.round(value * 100)}%`} />
              <ReferenceLine y={0.5} stroke="#a3abb2" strokeWidth={1.5} strokeDasharray="6 4" />
              <Tooltip {...TOOLTIP} labelFormatter={(plane) => `Bit ${plane}`} formatter={(value) => share(Number(value))} />
              <Legend iconType="plainline" itemSorter={null} formatter={legendText} height={20} />
              {ChannelLines({ channels })}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </figure>
      <table className="h-fit w-full text-right whitespace-nowrap tabular-nums">
        <caption className="pb-1 text-left text-xs text-muted">Bits set to 1 / packed entropy, of 8</caption>
        <thead className="text-muted">
          <tr>
            <th scope="col" className="text-left font-normal">Plane</th>
            {channels.map((item) => (
              <th key={item.channel} scope="col" className="font-normal">{CHANNEL_NAMES[item.channel]}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {planes.map((plane) => (
            <tr key={plane} className="border-t border-line">
              <th scope="row" className="text-left font-normal">
                <button type="button" aria-label={`Show bit ${plane}`} className="rounded py-0.5 underline decoration-line-strong underline-offset-2 hover:decoration-ore" onClick={() => onPlane(plane)}>
                  Bit {plane}
                </button>
              </th>
              {channels.map((item) => (
                <td key={item.channel}>
                  {share(item.planes[plane]!.ones)} / {item.planes[plane]!.entropy.toFixed(2)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ChiSquare({ channels }: { channels: ChannelStatistics[] }) {
  const data = channels[0]!.chi_square.map((point, index) => ({
    portion: point.portion,
    ...Object.fromEntries(channels.map((item) => [item.channel, item.chi_square[index]!.p_value])),
  }))
  if (channels.every((item) => item.chi_square.every((point) => point.p_value === null))) {
    return <p className="text-muted">This image has too few pixels or color values for the chi-square test.</p>
  }
  return (
    <figure className="flex h-full min-h-44 flex-col">
      <figcaption className="pb-1 text-xs text-muted">
        Test result for a growing part of the image, from the top left. A line that stays near 1 and then drops can
        mark where stored data ends. Smooth or finely textured images can also give high values.
      </figcaption>
      <div className="min-h-0 flex-1">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 6, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid {...GRID} vertical={false} />
            <XAxis {...AXIS} dataKey="portion" type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={(value) => `${value * 100}%`} height={18} />
            <YAxis {...AXIS} axisLine={false} domain={[0, 1]} ticks={[0, 0.5, 1]} width={30} />
            <ReferenceLine y={0.95} stroke="#a3abb2" strokeWidth={1.5} strokeDasharray="6 4" label={{ value: 'Closer look above 0.95', position: 'insideTopRight', fill: '#a3abb2', fontSize: 11, dy: 12 }} />
            <Tooltip
              {...TOOLTIP}
              labelFormatter={(value) => `First ${(Number(value) * 100).toFixed(1).replace('.0', '')}% of the image`}
              formatter={(value) => `p = ${Number(value).toFixed(4)}`}
            />
            <Legend iconType="plainline" itemSorter={null} formatter={legendText} height={20} />
            {ChannelLines({ channels })}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  )
}

function Swatch({ channel }: { channel: keyof typeof STYLES }) {
  return <span aria-hidden className="size-2.5 rounded-sm" style={{ background: STYLES[channel].color }} />
}
