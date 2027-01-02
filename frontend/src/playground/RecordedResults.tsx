import type { Recipe, RecordedFinding, Trial, Vocabulary } from '../api/client'
import { Section } from '../ui/controls'
import { describeSettings } from '../ui/format'
import { outcome, TESTS } from './findings'

/** Where the results come from, in the same words everywhere. */
const origin = ({ tool_version, format_version, created_at }: Recipe) =>
  `Recorded by STEGOMINE ${tool_version} on ${new Date(created_at).toLocaleDateString()}, file version ${format_version}`

function Levels({ findings, vocabulary }: { findings: RecordedFinding[]; vocabulary: Vocabulary }) {
  return (
    <dl className="mt-1 space-y-1">
      {findings.map(({ id, level, title, measured }) => (
        <div key={id}>
          <dt className="inline">{title}: </dt>
          <dd className="inline">
            {vocabulary.levels[level].label}. <span className="text-muted">{measured}</span>
          </dd>
        </div>
      ))}
    </dl>
  )
}

/** All results of an opened file, as they were recorded. */
export function RecordedResults({ recipe }: { recipe: Recipe }) {
  const { recorded, vocabulary } = recipe
  return (
    <details className="text-xs">
      <summary className="text-muted hover:text-ink">Recorded results in this file</summary>
      <p className="mt-2">{origin(recipe)}. They are shown as they were and not calculated again.</p>
      <h3 className="mt-2 font-medium">Original image</h3>
      <Levels findings={recorded.original.findings} vocabulary={vocabulary} />
      {recorded.trials.map((trial) => (
        <div key={trial.number}>
          <h3 className="mt-2 font-medium">Number {trial.number}: {describeSettings(trial.settings)}</h3>
          <Levels findings={trial.findings} vocabulary={vocabulary} />
        </div>
      ))}
    </details>
  )
}

/** The recorded results of one configuration beside those that were just calculated. */
export function RecordedTrial({ recipe, trial }: { recipe: Recipe; trial: Trial }) {
  const { recorded, vocabulary } = recipe
  const same = recorded.trials.find(
    ({ settings, seed }) =>
      seed === trial.seed &&
      settings.channels === trial.settings.channels &&
      settings.placement === trial.settings.placement &&
      settings.planes.join() === trial.settings.planes.join(),
  )
  if (!same) return null
  return (
    <Section title="Recorded and recalculated">
      <p className="text-xs text-muted">
        {origin(recipe)}. The results beside them were calculated now, under the current rules.
      </p>
      <table className="w-full text-right">
        <thead className="text-muted">
          <tr>
            <th scope="col" className="text-left font-normal">Test</th>
            <th scope="col" className="pl-2 font-normal">Recorded</th>
            <th scope="col" className="pl-2 font-normal">Recalculated</th>
          </tr>
        </thead>
        <tbody>
          {TESTS.map(({ id, name }) => {
            const then = same.findings.find((finding) => finding.id === id)
            const now = outcome({ findings: trial.findings, vocabulary }, id)
            return (
              <tr key={id} className="border-t border-line">
                <th scope="row" className="py-1 text-left font-normal text-muted">{name}</th>
                <td className="pl-2">{then ? vocabulary.levels[then.level].short : 'Not in the file'}</td>
                <td className={`pl-2 ${then && then.level !== now.level ? 'text-ore' : ''}`}>{now.text}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </Section>
  )
}
