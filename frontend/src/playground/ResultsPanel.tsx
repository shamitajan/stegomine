import { ChevronDown, ChevronUp, CircleCheck, LoaderCircle } from 'lucide-react'
import { lazy, Suspense, useRef, useState } from 'react'
import type { Finding, Vocabulary, ReportFormat } from '../api/client'
import { Button, Segmented } from '../ui/controls'
import { describeSettings, percent } from '../ui/format'
import { letter } from './configurations'
import { EXAMINED, outcome, TESTS } from './findings'
import { ExportPanel } from './ExportPanel'
import type { Row, Run } from './useExperiment'

// The chart library is large and not needed for the table.
const ResultsChart = lazy(() => import('./ResultsChart'))
const HistogramChange = lazy(() => import('./HistogramChange'))

type Tab = 'table' | 'chart' | 'histograms'

const STATUS = { waiting: 'Waiting', running: 'Running', stopped: 'Stopped' }

export function ResultsPanel({
  run,
  changed,
  onSelect,
  onSave,
}: {
  run: Run
  changed: boolean
  onSelect: (index: number) => void
  onSave: (format: ReportFormat, fingerprints: boolean) => void
}) {
  const body = useRef<HTMLDivElement>(null)
  const [exporting, setExporting] = useState(false)
  const finished = run.experiment !== null && run.rows.some((row) => row.status === 'done')
  const [tab, setTab] = useState<Tab>('table')
  const row = run.selected === null ? undefined : run.rows[run.selected]
  const [open, setOpen] = useState(true)
  const Toggle = open ? ChevronDown : ChevronUp
  return (
    <section aria-label="Results" className="shrink-0 border-t border-line bg-panel">
      <div className="flex items-center gap-3 px-3 py-2">
        <h2 className="text-[13px] font-semibold">Results</h2>
        {changed && !run.running && (
          <p className="min-w-0 truncate text-xs text-muted">The settings have changed since this run.</p>
        )}
        <div className="ml-auto">
          <Segmented
            label="Show results as"
            value={tab}
            options={[
              { value: 'table', label: 'Table' },
              { value: 'chart', label: 'Chart' },
              { value: 'histograms', label: 'Histograms', name: 'Histogram change' },
            ]}
            onChange={(next) => {
              setTab(next)
              setOpen(true)
            }}
          />
        </div>
        <Button aria-expanded={exporting} disabled={!finished || run.running} onClick={() => {
            setExporting(!exporting)
            setOpen(true)
            body.current?.scrollTo({ top: 0 })
          }}>
          Export
        </Button>
        <button
          type="button"
          aria-expanded={open}
          aria-label={open ? 'Collapse results' : 'Expand results'}
          onClick={() => setOpen(!open)}
          className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink"
        >
          <Toggle aria-hidden className="size-4" />
        </button>
      </div>
      {open && (
        <div ref={body} className="h-72 overflow-auto pb-2 [@media(max-height:800px)]:h-56 [@media(max-height:650px)]:h-40">
          {exporting && finished && <ExportPanel run={run} onSave={onSave} />}
          {run.differences && <Repetition run={run} />}
          {tab === 'table' && (
            <>
              <ResultsTable run={run} onSelect={onSelect} />
              <Notes run={run} />
            </>
          )}
          <Suspense fallback={null}>
            {tab === 'chart' && <ResultsChart run={run} onSelect={onSelect} />}
            {tab === 'histograms' &&
              (run.experiment && row?.status === 'done' ? (
                <HistogramChange before={run.experiment.channels} after={row.trial.channels} name={`${letter(run.selected!)}: ${describeSettings(row.configuration)}`} />
              ) : (
                <p className="px-3 text-muted">Choose a finished row in the table first.</p>
              ))}
          </Suspense>
        </div>
      )}
    </section>
  )
}

function Repetition({ run }: { run: Run }) {
  return (
    <>
      <Differences run={run} />
      <RuleChanges run={run} />
    </>
  )
}

/** Results that changed with the rules. They are neither errors nor differences of the image. */
function RuleChanges({ run }: { run: Run }) {
  const { ruleChanges, recorded } = run
  if (!ruleChanges?.length || !recorded) return null
  const { levels } = recorded.vocabulary
  const results = ruleChanges.length === 1 ? '1 result differs' : `${ruleChanges.length} results differ`
  return (
    <details className="border-t border-line px-3 py-1.5">
      <summary>
        <span role="status">{results} because the rules changed since STEGOMINE {recorded.tool_version}</span>
      </summary>
      <ul tabIndex={0} aria-label="Changed rules" className="max-h-28 overflow-y-auto pt-1">
        {ruleChanges.map(({ trial, finding, title, recorded: then, recalculated, places_differ }) => (
          <li key={`${trial} ${finding}`}>
            <span className="text-muted">{trial === null ? 'Original: ' : `Number ${trial} in the file: `}</span>
            {title}, recorded as {levels[then].label}, now {then === recalculated && 'still '}
            {levels[recalculated].label}
            {places_differ && then === recalculated && ', but for other planes, channels or rows'}
          </li>
        ))}
      </ul>
    </details>
  )
}

function Differences({ run }: { run: Run }) {
  const { differences, ruleChanges } = run
  if (!differences) return null
  if (!differences.length)
    return (
      <p role="status" className="flex items-center gap-1.5 border-t border-line px-3 py-1.5 text-good">
        <CircleCheck aria-hidden className="size-4" />
        {ruleChanges?.length ? 'Same figures as the opened file' : 'Same result as the opened file'}
      </p>
    )
  return (
    <details className="border-t border-line px-3 py-1.5">
      <summary className="text-ore">
        <span role="status">
          {differences.length === 1 ? '1 figure differs' : `${differences.length} figures differ`} from the opened file
        </span>
      </summary>
      <ul tabIndex={0} aria-label="Differences" className="max-h-28 overflow-y-auto pt-1">
        {differences.map(({ trial, figure, expected, found }, index) => (
          <li key={index}>
            <span className="text-muted">{trial === null ? 'Original: ' : `Number ${trial} in the file: `}</span>
            {figure}
            {expected && `, ${expected} in the file and ${found} here`}
          </li>
        ))}
      </ul>
    </details>
  )
}

const head = 'sticky top-0 bg-panel py-1.5 font-normal'

function ResultsTable({ run, onSelect }: { run: Run; onSelect: (index: number) => void }) {
  return (
    <table aria-label="Results by configuration" className="w-full text-right whitespace-nowrap tabular-nums">
      <thead className="text-muted">
        <tr>
          <th scope="col" className={`${head} pl-3 text-left`}>Configuration</th>
          {['Used', 'PSNR', 'SSIM', ...TESTS.map((test) => test.name), 'Recovered'].map((name) => (
            <th key={name} scope="col" className={`${head} pl-4 last:pr-3`}>{name}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        <tr className="border-t border-line">
          <th scope="row" className="py-1.5 pl-3 text-left font-normal text-muted">Original image</th>
          <Dash />
          <Dash />
          <Dash />
          {TESTS.map(({ id }) =>
            run.experiment ? <Outcome key={id} {...run.experiment} id={id} /> : <Dash key={id} />,
          )}
          <Dash />
        </tr>
        {run.rows.map((row, index) => (
          <ResultRow key={row.configuration.id} vocabulary={run.experiment?.vocabulary} row={row} index={index} selected={run.selected === index} onSelect={onSelect} />
        ))}
      </tbody>
    </table>
  )
}

const Dash = () => <td className="pl-4 text-muted last:pr-3">–</td>

function Outcome({ findings, vocabulary, id }: { findings: Finding[]; vocabulary: Vocabulary; id: string }) {
  const { level, text } = outcome({ findings, vocabulary }, id)
  return <td className={`pl-4 ${level === 'anomaly' ? 'text-ore' : level === 'no_result' ? 'text-muted' : ''}`}>{text}</td>
}

function ResultRow({
  row,
  index,
  selected,
  vocabulary,
  onSelect,
}: {
  row: Row
  vocabulary: Vocabulary | undefined
  index: number
  selected: boolean
  onSelect: (index: number) => void
}) {
  const done = row.status === 'done'
  const title = (
    <>
      <span className="mr-2 font-semibold text-ore">{letter(index)}</span>
      {describeSettings(row.configuration)}
    </>
  )
  return (
    <tr
      className={`border-t border-line ${done ? 'cursor-pointer hover:bg-raised' : ''} ${selected ? 'bg-raised shadow-[inset_2px_0_var(--color-ore)]' : ''}`}
      onClick={done ? () => onSelect(index) : undefined}
    >
      <th scope="row" className="pl-3 text-left font-normal">
        {done ? (
          // The click also reaches the row, which selects it.
          <button type="button" aria-pressed={selected} className="w-full py-1.5 text-left -outline-offset-2!">
            {title}
          </button>
        ) : (
          <span className="block py-1.5">{title}</span>
        )}
      </th>
      {done ? (
        <>
          <td className="pl-4">{percent(row.trial.payload_bytes, row.trial.capacity_bytes)}</td>
          <td className="pl-4">{row.trial.quality.psnr?.toFixed(2) ?? 'No change'}</td>
          <td className="pl-4">{row.trial.quality.ssim?.toFixed(4) ?? '–'}</td>
          {TESTS.map(({ id }) => vocabulary && <Outcome key={id} findings={row.trial.findings} vocabulary={vocabulary} id={id} />)}
          <td className={`pr-3 pl-4 ${row.trial.recovered ? 'text-good' : 'text-bad'}`}>
            {row.trial.recovered ? 'Verified' : 'Failed'}
          </td>
        </>
      ) : (
        <td colSpan={4 + TESTS.length} className="pr-3 pl-4 text-muted">
          <span className="inline-flex items-center gap-1.5">
            {row.status === 'running' && <LoaderCircle aria-hidden className="size-3.5 animate-spin" />}
            {row.status === 'skipped' ? `${row.message}, skipped` : STATUS[row.status]}
          </span>
        </td>
      )}
    </tr>
  )
}

function Notes({ run }: { run: Run }) {
  const unseen = run.rows.flatMap((row, index) =>
    row.status === 'done' && !row.configuration.planes.some((plane) => EXAMINED.includes(plane)) ? [letter(index)] : [],
  )
  const before = TESTS.filter(({ id }) => run.experiment && ['anomaly', 'mixed'].includes(outcome(run.experiment, id).level))
  if (!run.experiment) return null
  return (
    <div className="space-y-1 px-3 pt-2 text-xs text-muted">
      <p>
        PSNR is in dB. The tests are indicators, not proof. “Ordinary” does not mean that hidden data cannot be
        found.
      </p>
      {unseen.length > 0 && (
        <p>Only the check of JPEG colors can notice data in planes 6 and 7 ({unseen.join(', ')}).</p>
      )}
      {before.length > 0 && (
        <p>
          The original already gives an unusual result for {before.map(({ name }) => name.toLowerCase()).join(' and ')},
          so the same result in a row says little about the hidden data.
        </p>
      )}
    </div>
  )
}
