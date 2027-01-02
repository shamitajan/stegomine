import type { ReactNode } from 'react'
import { Download } from 'lucide-react'
import { api, type Experiment, type Recipe } from '../api/client'
import { EvidenceNotes } from '../evidence/AnalysisSections'
import { ComparisonFacts } from '../evidence/ComparisonFacts'
import { Button, Facts, Problem, Section } from '../ui/controls'
import { CHANNEL_NAMES, count, describeSettings } from '../ui/format'
import type { Case } from '../workspace/useCase'
import { letter } from './configurations'
import { EXAMINED, outcome, planeEstimate, TESTS } from './findings'
import { RecordedTrial } from './RecordedResults'
import type { DoneRow } from './useExperiment'

const time = (value: number) => (value < 1000 ? `${value.toFixed(1)} ms` : `${(value / 1000).toFixed(2)} s`)

/** Everything measured for the selected row, beside the same figures of the original. */
export function TrialEvidence({
  baseline,
  recorded,
  row,
  state,
  opened,
  onOpen,
}: {
  baseline: Experiment
  /** The opened file that this run repeats. */
  recorded: Recipe | null
  row: DoneRow
  state: Case
  opened: number | null
  onOpen: () => void
}) {
  const { trial, index } = row
  const after = { findings: trial.findings, vocabulary: baseline.vocabulary }
  const unclear = baseline.findings.filter(({ level }) => level === 'mixed' || level === 'no_result')
  const planes = [...new Set([...trial.settings.planes, 0])]
  return (
    <>
      <Section title={`${letter(index)}: ${describeSettings(trial.settings)}`}>
        <Facts
          rows={[
            ['Payload', `${count(trial.payload_bytes)} bytes`],
            ['Capacity', `${count(trial.capacity_bytes)} bytes`],
            ['Recovered', trial.recovered
              ? <span className="text-good">Every byte, digest valid</span>
              : <span className="text-bad">The payload did not come back intact</span>],
            ...(trial.seed ? [['Seed', <code className="font-mono text-xs">{trial.seed}</code>] as [string, ReactNode]] : []),
          ]}
        />
        {state.problem?.task === 'open-result' && <Problem>{state.problem.message}</Problem>}
        {opened === index ? (
          <a
            href={api.fileUrl(state.images.suspect!.image.id, true)}
            download={state.images.suspect!.image.filename}
            className="flex min-h-8 items-center justify-center gap-2 rounded bg-ore px-3 py-1.5 font-semibold text-ore-ink hover:bg-[#f2b356]"
          >
            <Download aria-hidden className="size-4" />
            Download stego image
          </a>
        ) : (
          <Button className="w-full" busy={state.task === 'open-result'} disabled={state.task !== null} onClick={onOpen}>
            Open as stego image
          </Button>
        )}
        <p className="text-xs text-muted">
          {opened === index
            ? 'This result is open in the viewer. Extract and Analyze work on it too.'
            : `Makes this image again and opens it in the viewer.${opened === null ? '' : ` The viewer now shows ${letter(opened)}.`}`}
        </p>
        {trial.settings.planes[0] !== trial.settings.bits - 1 && (
          <p className="text-xs text-muted">STEGOMINE 1.0.0 finds nothing in this image. Reading it needs 1.1.0 or later.</p>
        )}
      </Section>

      <Section title="Before and after">
        <p className="text-xs text-muted">{baseline.notice}</p>
        <Facts
          rows={TESTS.map(({ id, name }) => [
            name,
            `${outcome(baseline, id).text} → ${outcome(after, id).text}`,
          ])}
        />
        {trial.findings.filter((finding) => finding.level !== 'ordinary').map((finding) => (
          <div key={finding.id}>
            <h3 className="font-medium">
              {finding.title}{' '}
              <span className="font-normal text-muted">
                ({baseline.vocabulary.levels[finding.level].label}, {baseline.vocabulary.kinds[finding.kind].label.toLowerCase()})
              </span>
            </h3>
            {trial.in_original.includes(finding.id) && (
              <p className="text-xs text-ore">The original already had this result, so it says little about the hidden data.</p>
            )}
            <EvidenceNotes finding={finding} vocabulary={baseline.vocabulary} />
          </div>
        ))}
        {unclear.length > 0 && (
          <details className="text-xs">
            <summary className="text-muted hover:text-ink">Mixed or missing results before, with reasons</summary>
            {unclear.map((finding) => (
              <div key={finding.id} className="mt-2">
                <h3 className="font-medium">
                  {finding.title}{' '}
                  <span className="font-normal text-muted">({baseline.vocabulary.levels[finding.level].label})</span>
                </h3>
                <EvidenceNotes finding={finding} vocabulary={baseline.vocabulary} />
              </div>
            ))}
          </details>
        )}
        <p className="text-xs text-muted">{baseline.scope}</p>
        <table className="w-full text-right tabular-nums">
          <caption className="pb-1 text-left text-muted">Estimated share of replaced bits</caption>
          <thead className="text-muted">
            <tr>
              <th scope="col" className="text-left font-normal">Plane</th>
              <td />
              {trial.channels.map(({ channel }) => (
                <th key={channel} scope="col" className="pl-2 font-normal">{CHANNEL_NAMES[channel]}</th>
              ))}
            </tr>
          </thead>
          {planes.map((plane) => (
            <tbody key={plane} className="border-t border-line">
              {([['Before', baseline.channels], ['After', trial.channels]] as const).map(([label, channels]) => (
                <tr key={label}>
                  {label === 'Before' && (
                    <th scope="rowgroup" rowSpan={2} className="py-1 text-left align-top font-normal">
                      {plane === 0 ? '0 (lowest)' : plane}
                    </th>
                  )}
                  <th scope="row" className="py-0.5 text-left font-normal text-muted">{label}</th>
                  {channels.map((item) => (
                    <td key={item.channel} className="pl-2">{planeEstimate(item, plane)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          ))}
        </table>
        <p className="text-xs text-muted">
          Compare before with after. Drawings and some small photographs give high values without hidden data.
          {planes.some((plane) => !EXAMINED.includes(plane)) && ' Planes 6 and 7 are not estimated.'}
        </p>
      </Section>

      {recorded && <RecordedTrial recipe={recorded} trial={trial} />}

      <Section title="Image quality">
        <ComparisonFacts comparison={trial.quality} />
      </Section>

      <Section title="Time on this computer">
        <Facts rows={[['Embed', time(trial.embed_ms)], ['Extract', time(trial.extract_ms)]]} />
        <p className="text-xs text-muted">One run. Other programs and the first use can change these times.</p>
      </Section>
    </>
  )
}
