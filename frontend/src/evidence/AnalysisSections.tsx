import { Activity, CircleCheck, CircleHelp, Eye, Pickaxe } from 'lucide-react'
import type { Analysis, ExtraBytes, Finding, Level, Metadata, Vocabulary } from '../api/client'
import { Section } from '../ui/controls'
import { bytes, CHANNEL_NAMES, count } from '../ui/format'

const LOOKS: Record<Level, { icon: typeof Eye; tone: string }> = {
  confirmed: { icon: Pickaxe, tone: 'text-ore' },
  suspected: { icon: Eye, tone: 'text-ore' },
  anomaly: { icon: Activity, tone: 'text-ink' },
  mixed: { icon: CircleHelp, tone: 'text-ink' },
  ordinary: { icon: CircleCheck, tone: 'text-muted' },
  no_result: { icon: CircleHelp, tone: 'text-muted' },
}

export function AnalysisSections({ analysis }: { analysis: Analysis }) {
  const { channels, metadata, summary, vocabulary } = analysis
  const { icon: Icon, tone } = LOOKS[summary.level]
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
            <FindingItem key={finding.id} finding={finding} vocabulary={vocabulary} />
          ))}
        </ul>
        <details className="text-xs">
          <summary className="text-muted hover:text-ink">How to read these labels</summary>
          {([['Kinds of evidence', vocabulary.kinds], ['Results', vocabulary.levels]] as const).map(([heading, terms]) => (
            <div key={heading} className="mt-2">
              <h3 className="font-semibold">{heading}</h3>
              <dl className="mt-1 space-y-1.5">
                {Object.values(terms).map(({ label, meaning }) => (
                  <div key={label}>
                    <dt className="font-medium">{label}</dt>
                    <dd className="text-muted">{meaning}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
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

/** What belongs beside a result: its size, what agrees or disagrees, and how common it is. */
export function EvidenceNotes({ finding }: { finding: Finding }) {
  const notes = [
    ['Estimated size', finding.size?.text],
    ['Other tests with an alarm', finding.supported_by.join('; ')],
    ['Speaks against it', finding.contradicted_by.join('; ')],
    ['Compared with ordinary images', finding.reference?.text],
  ].filter(([, text]) => text)
  if (notes.length === 0) return null
  return (
    <dl className="mt-1 space-y-1 text-xs">
      {notes.map(([name, text]) => (
        <div key={name}>
          <dt className="inline text-muted">{name}: </dt>
          <dd className="inline">{text}</dd>
        </div>
      ))}
    </dl>
  )
}

function FindingItem({ finding, vocabulary }: { finding: Finding; vocabulary: Vocabulary }) {
  const { icon: Icon, tone } = LOOKS[finding.level]
  return (
    <li className="py-3 first:pt-0 last:pb-0">
      <p className={`flex items-center gap-1.5 text-xs ${tone}`}>
        <Icon aria-hidden className="size-3.5" />
        <span>{vocabulary.levels[finding.level].label}</span>
        <span className="ml-auto text-muted">{vocabulary.kinds[finding.kind].label}</span>
      </p>
      <h3 className="font-medium">{finding.title}</h3>
      <p>{finding.measured}</p>
      <EvidenceNotes finding={finding} />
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
