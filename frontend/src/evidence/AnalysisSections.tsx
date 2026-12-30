import { Activity, CircleCheck, CircleHelp, Eye, Pickaxe } from 'lucide-react'
import type { Analysis, ExtraBytes, Finding, Level, Metadata } from '../api/client'
import { Section } from '../ui/controls'
import { bytes, CHANNEL_NAMES, count } from '../ui/format'

const LEVELS: Record<Level, { label: string; icon: typeof Eye; tone: string }> = {
  confirmed: { label: 'Confirmed', icon: Pickaxe, tone: 'text-ore' },
  suspected: { label: 'Suspected hidden data', icon: Eye, tone: 'text-ore' },
  anomaly: { label: 'Statistical anomaly', icon: Activity, tone: 'text-ink' },
  mixed: { label: 'Mixed signals', icon: CircleHelp, tone: 'text-ink' },
  ordinary: { label: 'Nothing unusual', icon: CircleCheck, tone: 'text-muted' },
  no_result: { label: 'No result', icon: CircleHelp, tone: 'text-muted' },
}

export function AnalysisSections({ analysis }: { analysis: Analysis }) {
  const { channels, metadata, summary } = analysis
  const { icon: Icon, tone } = LEVELS[summary.level]
  return (
    <>
      <Section title="Findings">
        <div className="rounded border border-line-strong/60 bg-ground p-3">
          <p className={`flex items-center gap-2 font-semibold ${tone}`}>
            <Icon aria-hidden className="size-4 shrink-0" />
            {summary.title}
          </p>
          <p className="mt-1">{summary.text}</p>
        </div>
        <p className="text-xs text-muted">{analysis.notice}</p>
        <ul className="divide-y divide-line">
          {analysis.findings.map((finding) => (
            <FindingItem key={finding.id} finding={finding} />
          ))}
        </ul>
        <details className="text-xs">
          <summary className="text-muted hover:text-ink">How to read these labels</summary>
          <dl className="mt-1.5 space-y-1.5">
            {(
              [
                ['Confirmed', 'A valid STEGOMINE header was read from the pixels.'],
                ['Suspected hidden data', 'The file holds bytes that do not belong to the picture. They may be harmless.'],
                ['Statistical anomaly', 'A measurement is unusual. Ordinary images often cause this too.'],
                ['Mixed signals', 'Only part of the evidence points to a change.'],
              ] as const
            ).map(([name, meaning]) => (
              <div key={name}>
                <dt className="font-medium">{name}</dt>
                <dd className="text-muted">{meaning}</dd>
              </div>
            ))}
          </dl>
        </details>
      </Section>

      <Section title="Channel statistics">
        <table className="w-full text-right tabular-nums">
          <thead className="text-muted">
            <tr>
              <td />
              {channels.map((item) => (
                <th key={item.channel} scope="col" className="pl-2 font-normal">{CHANNEL_NAMES[item.channel]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(
              [
                ['Entropy, of 8', (item) => item.entropy.toFixed(3)],
                ['LSB entropy, of 8', (item) => item.planes[0]!.entropy.toFixed(3)],
                ['LSBs set to 1', (item) => `${(item.planes[0]!.ones * 100).toFixed(1)}%`],
                ['Mean', (item) => item.mean.toFixed(1)],
                ['Deviation', (item) => item.deviation.toFixed(1)],
                ['Range', (item) => `${item.minimum}–${item.maximum}`],
                ['Values used', (item) => count(item.distinct_values)],
              ] as [string, (item: Analysis['channels'][number]) => string][]
            ).map(([label, read]) => (
              <tr key={label} className="border-t border-line">
                <th scope="row" className="py-1 text-left font-normal text-muted">{label}</th>
                {channels.map((item) => (
                  <td key={item.channel} className="pl-2">{read(item)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title="Metadata">
        {metadata.entries.length === 0 && <p className="text-muted">The file stores no text, camera or date details.</p>}
        {metadata.entries.map((entry, index) => (
          <div key={index}>
            <div className="text-muted">
              {entry.name} <span className="font-mono text-[11px]">{entry.source}</span>
            </div>
            <div className="max-h-32 overflow-y-auto break-words whitespace-pre-wrap">
              {entry.value}
              {entry.truncated && <span className="text-muted"> (shortened)</span>}
            </div>
          </div>
        ))}
        {metadata.entries_omitted > 0 && <p className="text-muted">{count(metadata.entries_omitted)} more are not shown.</p>}
        <ExtraBytesList metadata={metadata} />
        <details>
          <summary className="text-muted hover:text-ink">PNG sections</summary>
          <table className="mt-2 w-full tabular-nums">
            <tbody>
              {metadata.chunks.map((chunk) => (
                <tr key={chunk.kind} className="border-t border-line">
                  <th scope="row" className="py-1 text-left font-mono text-xs font-normal">{chunk.kind}</th>
                  <td className="px-2">
                    {chunk.description ?? 'Not standard'}
                    {chunk.count > 1 && <span className="text-muted"> ×{count(chunk.count)}</span>}
                  </td>
                  <td className="text-right whitespace-nowrap">{bytes(chunk.total_bytes)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </Section>
    </>
  )
}

function ExtraBytesList({ metadata }: { metadata: Metadata }) {
  const places: [string, ExtraBytes | null][] = [
    ['Behind the compressed pixels', metadata.pixel_data.after_stream],
    ['Below the last row', metadata.pixel_data.after_rows],
    ['After image end', metadata.trailing],
  ]
  const found = [
    ...places.filter(([, extra]) => extra),
    ...metadata.notes.map((note): [string, ExtraBytes | null] => [`${note.kind}: ${note.text}`, note.extra]),
  ]
  if (found.length === 0) return null
  return (
    <div>
      <h3 className="font-medium">Bytes outside the picture</h3>
      <ul className="mt-1 space-y-2">
        {found.map(([place, extra], index) => (
          <li key={index}>
            <span className="text-muted">{place}</span>
            {extra && (
              <>
                <div>
                  {extra.complete ? '' : 'More than '}
                  {bytes(extra.length)}, {extra.recognized_as ?? 'type unknown'}
                </div>
                <code className="block font-mono text-[11px] break-all">{extra.preview_hex}</code>
              </>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

function FindingItem({ finding }: { finding: Finding }) {
  const { label, icon: Icon, tone } = LEVELS[finding.level]
  return (
    <li className="py-3 first:pt-0 last:pb-0">
      <p className={`flex items-center gap-1.5 text-xs ${tone}`}>
        <Icon aria-hidden className="size-3.5" />
        {label}
      </p>
      <h3 className="font-medium">{finding.title}</h3>
      <p>{finding.measured}</p>
      <details className="mt-1 text-xs">
        <summary className="text-muted hover:text-ink">What this means</summary>
        <div className="mt-1.5 space-y-1.5">
          <p>{finding.meaning}</p>
          <p>{finding.rule}</p>
          <p>
            <span className="text-muted">Innocent explanation: </span>
            {finding.innocent_explanation}
          </p>
        </div>
      </details>
    </li>
  )
}
