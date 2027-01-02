import { Activity, CircleCheck, CircleHelp, Eye, Pickaxe } from 'lucide-react'
import type { Analysis, Channel, ExtraBytes, Finding, Group, Level, Metadata, Overview, Vocabulary } from '../api/client'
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
        <OverviewList overview={analysis.overview} vocabulary={vocabulary} />
        {(Object.keys(vocabulary.groups) as Group[]).map((group) => (
          <FindingGroup key={group} group={group} analysis={analysis} />
        ))}
        <details className="text-xs">
          <summary className="text-muted hover:text-ink">How to read these labels</summary>
          {(
            [
              ['Groups', vocabulary.groups],
              ['Kinds of evidence', vocabulary.kinds],
              ['Results', vocabulary.levels],
              ['Reasons', vocabulary.reasons],
              ['Related findings', vocabulary.links],
            ] as const
          ).map(([heading, terms]) => (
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

function Bullets({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1 pl-4">
      {items.map((text) => <li key={text}>{text}</li>)}
    </ul>
  )
}

/** The separate lines of evidence. Several findings of one line do not confirm each other. */
function OverviewList({ overview, vocabulary }: { overview: Overview; vocabulary: Vocabulary }) {
  const { lines, disagreements, notes, not_examined, limits } = overview
  return (
    <section aria-label="Lines of evidence" className="space-y-2">
      <h3 className="font-medium">Lines of evidence</h3>
      <dl className="divide-y divide-line rounded border border-line">
        {lines.map((line) => (
          <div key={line.id} className="px-3 py-2">
            <dt className="flex gap-2">
              <span>{line.title}</span>
              <span className={`ml-auto text-right text-xs ${LOOKS[line.level].tone}`}>{vocabulary.levels[line.level].label}</span>
            </dt>
            <dd className="text-xs text-muted">{line.text}</dd>
          </div>
        ))}
      </dl>
      {disagreements.length > 0 && (
        <div className="text-xs">
          <h4 className="font-medium">What does not fit together</h4>
          <Bullets items={disagreements} />
        </div>
      )}
      {notes.length > 0 && (
        <div className="text-xs">
          <h4 className="font-medium">Keep in mind</h4>
          <Bullets items={notes} />
        </div>
      )}
      <details className="text-xs">
        <summary className="text-muted hover:text-ink">Not examined, and known limits</summary>
        <h4 className="mt-2 font-medium">Not examined</h4>
        <Bullets items={not_examined} />
        {limits.length > 0 && (
          <>
            <h4 className="mt-2 font-medium">Known limits of the pixel tests</h4>
            <Bullets items={limits} />
          </>
        )}
      </details>
    </section>
  )
}

function FindingGroup({ group, analysis }: { group: Group; analysis: Analysis }) {
  const { vocabulary } = analysis
  const findings = analysis.findings.filter((finding) => finding.group === group)
  if (findings.length === 0) return null
  const name = `${vocabulary.groups[group].label} (${findings.length})`
  const list = (
    <ul aria-label={vocabulary.groups[group].label} className="divide-y divide-line">
      {findings.map((finding) => (
        <FindingItem key={finding.id} finding={finding} vocabulary={vocabulary} />
      ))}
    </ul>
  )
  if (group === 'nothing_found')
    return (
      <details className="border-t border-line pt-3">
        <summary className="font-medium">{name}</summary>
        <div className="pt-3">{list}</div>
      </details>
    )
  return (
    <div className="border-t border-line pt-3">
      <h3 className="pb-2 text-xs font-semibold text-muted">{name}</h3>
      {list}
    </div>
  )
}

/** What belongs beside a result: its size, its reasons, related findings, and how common it is. */
export function EvidenceNotes({ finding, vocabulary }: { finding: Finding; vocabulary: Vocabulary }) {
  const { notes, reasons, links } = vocabulary
  const rows = [
    [notes.size.label, finding.size?.text],
    [notes.supported_by.label, finding.supported_by.join('; ')],
    ...finding.reasons.map(({ kind, source, where, text }) => [
      reasons[kind].label,
      `${source}${where && ` (${where})`}. ${text}`,
    ]),
    ...finding.related.map(({ kind, text }) => [links[kind].label, text]),
    [notes.reference.label, finding.reference?.text],
    [notes.false_finds.label, finding.false_finds?.text],
  ].filter(([, text]) => text)
  if (rows.length === 0) return null
  return (
    <dl className="mt-1 space-y-1 text-xs">
      {rows.map(([name, text], index) => (
        <div key={index}>
          <dt className="inline text-muted">{name}: </dt>
          <dd className="inline">{text}</dd>
        </div>
      ))}
    </dl>
  )
}

const share = (value: number) => `${(Math.min(1, Math.max(0, value)) * 100).toFixed(1)}%`

/** Every measured value beside its limit. */
function Values({ finding, vocabulary }: { finding: Finding; vocabulary: Vocabulary }) {
  const { measurements } = finding
  if (measurements.length === 0) return null
  const channels: Channel[] = ['R', 'G', 'B']
  return (
    <table className="w-full text-right tabular-nums">
      <caption className="pb-1 text-left text-muted">
        {vocabulary.notes.measurements.label}. An asterisk marks a channel with all it needs.
      </caption>
      <thead className="text-muted">
        <tr>
          <th scope="col" className="text-left font-normal">Plane</th>
          {channels.map((name) => (
            <th key={name} scope="col" className="pl-2 font-normal">{CHANNEL_NAMES[name]}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {[...new Set(measurements.map(({ plane }) => plane))].sort().map((plane) => (
          <tr key={plane} className="border-t border-line">
            <th scope="row" className="py-1 text-left font-normal">{plane}</th>
            {channels.map((name) => {
              const item = measurements.find((value) => value.plane === plane && value.channel === name)
              return (
                <td key={name} className="pl-2">
                  {item ? `${share(item.value)} of ${share(item.limit)}${item.reached ? ' *' : ''}` : '–'}
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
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
      <h4 className="font-medium">{finding.title}</h4>
      <p>{finding.measured}</p>
      <EvidenceNotes finding={finding} vocabulary={vocabulary} />
      <details className="mt-1 text-xs">
        <summary className="text-muted hover:text-ink">What this means</summary>
        <div className="mt-1.5 space-y-1.5">
          <p>{finding.meaning}</p>
          <p>{finding.rule}</p>
          <p>
            <span className="text-muted">Innocent explanation: </span>
            {finding.innocent_explanation}
          </p>
          <Values finding={finding} vocabulary={vocabulary} />
        </div>
      </details>
    </li>
  )
}
