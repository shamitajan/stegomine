import { ChevronDown, ChevronUp } from 'lucide-react'
import { useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Analysis, Channel, ChannelStatistics, Finding, Transparency } from '../api/client'
import { Facts, Segmented } from '../ui/controls'
import { CHANNEL_NAMES, count } from '../ui/format'

type Tab = 'histogram' | 'planes' | 'order' | 'chi' | 'transparency'

// Checked for contrast on the panel color. The dashes tell the lines apart without color.
const STYLES = {
  R: { color: '#e5675c', dash: undefined },
  G: { color: '#3f9e63', dash: '9 4' },
  B: { color: '#5b8def', dash: '2 4' },
  A: { color: '#c9ced3', dash: undefined },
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
const PLANES = [5, 4, 3, 2, 1, 0]
const share = (value: number) => `${(value * 100).toFixed(1)}%`
/** Estimates can fall slightly outside 0 to 100%. */
const percentage = (value: number | null) => (value === null ? '–' : share(Math.min(1, Math.max(0, value))))

export default function StatisticsPanel({
  name,
  analysis: { channels, findings, transparency, pixel_note: note },
  onPlane,
}: {
  name: string
  analysis: Analysis
  /** Without a channel, the viewer keeps the one it shows. */
  onPlane: (plane: number, channel?: Channel | 'A') => void
}) {
  const [chosen, setTab] = useState<Tab>('histogram')
  const tab = chosen === 'transparency' && !transparency ? 'histogram' : chosen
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
              { value: 'order', label: 'In order', name: 'Data in order' },
              { value: 'chi', label: 'Chi-square' },
              ...(transparency ? [{ value: 'transparency' as const, label: 'Transparency' }] : []),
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
          {tab === 'planes' && <Planes channels={channels} findings={findings} note={note} onPlane={onPlane} />}
          {tab === 'order' && (note ? <p>{note}</p> : <InOrder channels={channels} findings={findings} />)}
          {tab === 'chi' && (note ? <p>{note}</p> : <ChiSquare channels={channels} />)}
          {tab === 'transparency' && transparency && <TransparencyChannel found={transparency} onPlane={(plane) => onPlane(plane, 'A')} />}
        </div>
      )}
    </section>
  )
}

/** With `before`, the original is drawn as a gray line over the measured image. */
export function Histograms({ channels, before }: { channels: { channel: keyof typeof STYLES; histogram: number[] }[]; before?: ChannelStatistics[] }) {
  // One scale for all three, so their heights can be compared.
  const top = Math.max(...[...channels, ...(before ?? [])].flatMap((item) => item.histogram))
  return (
    <div className={`grid h-full gap-4 ${channels.length > 1 ? 'sm:grid-cols-3' : ''}`}>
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

/** The estimate for each plane and channel. Every cell opens that bit plane in the viewer. */
function ReplacedBits({ channels, findings, onPlane }: { channels: ChannelStatistics[]; findings: Finding[]; onPlane: (plane: number, channel: Channel) => void }) {
  const finding = findings.find((item) => item.id === 'replaced_bits')
  return (
    <table aria-label="Replaced bits by plane" className="h-fit w-full text-right whitespace-nowrap tabular-nums">
      <caption className="pb-1 text-left text-xs whitespace-normal text-muted">
        Estimated share of replaced bits. {finding?.level === 'no_result' ? 'Not reliable for this image. ' : ''}Choose a value to see that plane.
      </caption>
      <thead className="text-muted">
        <tr>
          <th scope="col" className="text-left font-normal">Plane</th>
          {channels.map((item) => (
            <th key={item.channel} scope="col" className="pr-1.5 font-normal">{CHANNEL_NAMES[item.channel]}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {PLANES.map((plane) => {
          const marked = finding?.places.find((place) => place.plane === plane)?.channels ?? []
          return (
            <tr key={plane} className="border-t border-line">
              <th scope="row" className="text-left font-normal">Bit {plane}</th>
              {channels.map((item) => {
                const text = percentage(item.weighted.planes[plane]!.estimate)
                const unusual = marked.includes(item.channel)
                return (
                  <td key={item.channel}>
                    <button
                      type="button"
                      aria-label={`${CHANNEL_NAMES[item.channel]}, bit ${plane}: ${text}${unusual ? ', unusual' : ''}`}
                      onClick={() => onPlane(plane, item.channel)}
                      className={`rounded border px-1.5 py-px hover:bg-raised ${unusual ? 'border-ore font-semibold text-ore' : 'border-transparent'}`}
                    >
                      {text}
                    </button>
                  </td>
                )
              })}
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

/** The share of replaced bits from the top of the image to the bottom, for one plane. */
function InOrder({ channels, findings }: { channels: ChannelStatistics[]; findings: Finding[] }) {
  const places = findings.find((item) => item.id === 'data_in_order')?.places ?? []
  const [plane, setPlane] = useState(places[0]?.plane ?? 0)
  const strips = channels.map((item) => item.weighted.planes[plane]!.bands)
  const here = places.filter((place) => place.plane === plane && place.start !== null)
  const data = strips[0]!.map((_, index) => ({
    middle: (index + 0.5) / strips[0]!.length,
    ...Object.fromEntries(channels.map((item, at) => [item.channel, strips[at]![index]])),
  }))
  return (
    <figure className="flex h-full min-h-44 flex-col">
      <figcaption className="flex flex-wrap items-center gap-x-4 gap-y-1 pb-1 text-xs text-muted">
        <span className="min-w-0 flex-1 basis-72">
          Estimated share of replaced bits from the top of the image to the bottom. Data stored in order raises it in
          one run of rows.{' '}
          {here.map((place) => `Marked: rows from ${share(place.start!)} to ${share(place.end!)} of the height.`).join(' ')}
        </span>
        <Segmented label="Plane" value={plane} options={[0, 1, 2, 3, 4, 5].map((bit) => ({ value: bit, label: String(bit), name: `Plane ${bit}` }))} onChange={setPlane} />
      </figcaption>
      {strips.every((strip) => strip.every((value) => value === null)) ? (
        <p className="text-muted">No pixel of this image can be used for this plane.</p>
      ) : (
        <div className="min-h-0 flex-1">
          <ResponsiveContainer>
            <LineChart data={data} margin={{ top: 6, right: 12, bottom: 0, left: 0 }}>
              <CartesianGrid {...GRID} vertical={false} />
              <XAxis {...AXIS} dataKey="middle" type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={(value) => (value === 0 ? 'Top' : value === 1 ? 'Bottom' : `${value * 100}%`)} height={18} />
              <YAxis {...AXIS} axisLine={false} domain={[0, 1]} allowDataOverflow ticks={[0, 0.5, 1]} width={40} tickFormatter={(value) => `${value * 100}%`} />
              {here.map((place) => (
                <ReferenceArea key={`${place.start}`} x1={place.start!} x2={place.end!} fill="#e8a33d" fillOpacity={0.16} stroke="#e8a33d" strokeDasharray="4 3" />
              ))}
              <Tooltip {...TOOLTIP} labelFormatter={(value) => `${share(Number(value))} from the top`} formatter={(value) => share(Number(value))} />
              <Legend iconType="plainline" itemSorter={null} formatter={legendText} height={20} />
              {ChannelLines({ channels })}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </figure>
  )
}

function Planes({ channels, findings, note, onPlane }: { channels: ChannelStatistics[]; findings: Finding[]; note: string | null; onPlane: (plane: number, channel?: Channel) => void }) {
  const planes = [7, 6, 5, 4, 3, 2, 1, 0]
  const data = planes.map((plane) => ({
    plane,
    ...Object.fromEntries(channels.map((item) => [item.channel, item.planes[plane]!.transitions])),
  }))
  return (
    <div className="grid gap-x-6 gap-y-4 md:grid-cols-2 2xl:grid-cols-3">
      {note ? <p>{note}</p> : <ReplacedBits channels={channels} findings={findings} onPlane={onPlane} />}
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

function TransparencyChannel({ found, onPlane }: { found: Transparency; onPlane: (plane: number) => void }) {
  return (
    <div className="grid gap-x-6 gap-y-4 md:grid-cols-3">
      <div className="h-48">
        <Histograms channels={[{ channel: 'A', histogram: found.histogram }]} />
      </div>
      <div className="space-y-3">
        <Facts
          rows={[
            ['Opaque pixels', share(found.opaque)],
            ['Partly transparent', share(found.partial)],
            ['Fully transparent', share(found.clear)],
            ...(found.clear ? [['Colors they store', count(found.clear_colors)] as [string, string]] : []),
            ['Values used', `${count(found.distinct_values)}, from ${found.minimum} to ${found.maximum}`],
          ]}
        />
        <p className="text-xs text-muted">These figures raise no alarm, because no limit for them has been tested.</p>
      </div>
      <table aria-label="Transparency by plane" className="h-fit w-full text-right whitespace-nowrap tabular-nums">
        <caption className="pb-1 text-left text-xs text-muted">Bits set to 1 / neighbors that differ</caption>
        <tbody>
          {[...found.planes].reverse().map((item) => (
            <tr key={item.plane} className="border-t border-line">
              <th scope="row" className="text-left font-normal">
                <button type="button" aria-label={`Show transparency bit ${item.plane}`} className="rounded py-0.5 underline decoration-line-strong underline-offset-2 hover:decoration-ore" onClick={() => onPlane(item.plane)}>
                  Bit {item.plane}
                </button>
              </th>
              <td>
                {share(item.ones)} / {item.transitions === null ? '–' : share(item.transitions)}
              </td>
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
