import { CircleCheck, History, PanelLeft, PanelRight, X } from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { AnalyzeForm } from './controls/AnalyzeForm'
import { ExtractForm } from './controls/ExtractForm'
import { HideForm } from './controls/HideForm'
import { ImageSlot } from './controls/ImageSlot'
import { EMPTY_DRAFT, payloadBytes, useCapacity, type HideDraft } from './controls/useCapacity'
import { EvidencePanel } from './evidence/EvidencePanel'
import { Problem, Section, Segmented } from './ui/controls'
import { PlaygroundForm } from './playground/PlaygroundForm'
import { ResultsPanel } from './playground/ResultsPanel'
import { TrialEvidence } from './playground/TrialEvidence'
import { useExperiment } from './playground/useExperiment'
import { NO_LENS, type Lens } from './viewer/lens'
import { Viewer, type View } from './viewer/Viewer'
import { HistoryDialog } from './workspace/HistoryDialog'
import { useCase, type Operation, type Slot } from './workspace/useCase'
import { useComparison } from './workspace/useComparison'

// The chart library is large and only needed after an analysis.
const StatisticsPanel = lazy(() => import('./analysis/StatisticsPanel'))

export function App() {
  const state = useCase()
  const [operation, setOperation] = useState<Operation>('hide')
  const [view, setView] = useState<View>('original')
  const [lens, setLens] = useState<Lens>(NO_LENS)
  const [draft, setDraft] = useState<HideDraft>(EMPTY_DRAFT)
  const [drawer, setDrawer] = useState<'controls' | 'evidence' | null>('controls')
  const [history, setHistory] = useState(false)
  const capacity = useCapacity(state.images.original?.image.id, draft)

  const experiment = useExperiment(state)
  const trial = operation === 'playground' ? experiment.selected : null

  const comparison = useComparison(state.images, operation === 'analyze' || view === 'difference')
  const analyzed = operation === 'analyze' ? (state.images[state.active] ?? state.images.original ?? state.images.suspect) : null

  const change = (next: Partial<HideDraft>) => setDraft((current) => ({ ...current, ...next }))

  // Follow newly opened images without overriding a view the user picked for them.
  const [lastActive, setLastActive] = useState<Slot>(state.active)
  const suspectId = state.images.suspect?.image.id
  const [lastSuspect, setLastSuspect] = useState(suspectId)
  if (state.active !== lastActive || suspectId !== lastSuspect) {
    setLastActive(state.active)
    setLastSuspect(suspectId)
    if (view === 'original' || view === 'suspect') setView(state.active)
  }

  // Without this, a file dropped beside an image slot would replace the whole application.
  useEffect(() => {
    const block = (event: DragEvent) => event.preventDefault()
    window.addEventListener('dragover', block)
    window.addEventListener('drop', block)
    return () => {
      window.removeEventListener('dragover', block)
      window.removeEventListener('drop', block)
    }
  }, [])

  const drawerClass = (name: 'controls' | 'evidence') =>
    `scroll-pb-28 overflow-y-auto bg-panel lg:relative max-lg:absolute max-lg:inset-y-0 max-lg:z-10 max-lg:w-[min(320px,88vw)] max-lg:shadow-2xl ${
      drawer === name ? '' : 'max-lg:hidden'
    }`

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-line bg-panel px-4 py-2.5">
        <img src="/favicon.svg" alt="" className="size-6" />
        <h1 className="text-[15px] font-semibold tracking-wide">STEGOMINE</h1>
        {!state.notice && <p className="text-muted max-md:hidden">Hide in Plain Sight. Discover What Lies Beneath.</p>}
        <Notice text={state.notice} onDismiss={state.dismissNotice} />
        <nav aria-label="Workspace" className="ml-auto flex items-center gap-1">
          <HeaderButton
            icon={PanelLeft}
            label="Controls"
            className="lg:hidden"
            pressed={drawer === 'controls'}
            onClick={() => setDrawer(drawer === 'controls' ? null : 'controls')}
          />
          <HeaderButton
            icon={PanelRight}
            label="Evidence"
            className="lg:hidden"
            pressed={drawer === 'evidence'}
            onClick={() => setDrawer(drawer === 'evidence' ? null : 'evidence')}
          />
          <HeaderButton icon={History} label="History" onClick={() => setHistory(true)} />
        </nav>
      </header>

      {state.problem?.task === 'start' && (
        <div className="p-3">
          <Problem>
            {state.problem.message}{' '}
            <button type="button" className="underline underline-offset-2" onClick={() => location.reload()}>
              Try again
            </button>
          </Problem>
        </div>
      )}

      <main className="relative flex min-h-0 flex-1">
        <aside aria-label="Controls" className={`${drawerClass('controls')} border-r border-line max-lg:left-0 lg:w-80 lg:shrink-0`}>
          <Section title="Images">
            <ImageSlot slot="original" state={state} />
            <ImageSlot slot="suspect" state={state} />
          </Section>
          <div className="border-b border-line px-4 py-3">
            <Segmented
              label="Operation"
              value={operation}
              options={[
                { value: 'hide', label: 'Hide' },
                { value: 'extract', label: 'Extract' },
                { value: 'analyze', label: 'Analyze' },
                { value: 'playground', label: 'Playground' },
              ]}
              onChange={setOperation}
            />
          </div>
          {operation === 'hide' && (
            <HideForm
              state={state}
              draft={draft}
              capacity={capacity}
              onChange={change}
              onHidden={() => {
                change({ password: '' })
                setView('slider')
                setDrawer('evidence')
              }}
            />
          )}
          {operation === 'extract' && <ExtractForm key={suspectId ?? 'none'} state={state} onRecovered={() => setDrawer('evidence')} />}
          {operation === 'analyze' && <AnalyzeForm state={state} onAnalyzed={() => setDrawer('evidence')} />}
          {operation === 'playground' && (
            <PlaygroundForm state={state} experiment={experiment} onStarted={() => setDrawer(null)} />
          )}
        </aside>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <Viewer state={state} view={view} onView={setView} lens={lens} onLens={setLens} comparison={comparison} />
          {analyzed?.analysis && (
            <Suspense fallback={null}>
              <StatisticsPanel
                name={analyzed.image.filename}
                channels={analyzed.analysis.channels}
                findings={analyzed.analysis.findings}
                onPlane={(plane, channel) => {
                  setLens({ ...lens, plane, channel: channel ?? lens.channel })
                  if (view === 'difference') setView(state.active)
                }}
              />
            </Suspense>
          )}
          {operation === 'playground' && experiment.run && (
            <ResultsPanel
              run={experiment.run}
              changed={experiment.changed}
              onSelect={(index) => {
                experiment.select(index)
                setDrawer('evidence')
              }}
              onSave={(format, fingerprints) => void experiment.save(format, fingerprints)}
            />
          )}
        </div>

        {/* Experiment figures hold nothing to focus, so the panel itself takes the focus for scrolling. */}
        <aside aria-label="Evidence" tabIndex={trial ? 0 : undefined} className={`${drawerClass('evidence')} border-l border-line max-lg:right-0 lg:w-80 lg:shrink-0`}>
          {trial ? (
            <TrialEvidence
              baseline={experiment.run!.experiment!}
              row={trial}
              state={state}
              opened={experiment.opened}
              onOpen={async () => {
                if (await experiment.open(trial.index)) {
                  setView('slider')
                  setDrawer(null)
                }
              }}
            />
          ) : (
            <EvidencePanel state={state} operation={operation} capacity={capacity} payloadSize={payloadBytes(draft)} comparison={comparison} />
          )}
        </aside>
      </main>

      {history && (
        <HistoryDialog
          state={state}
          onClose={() => setHistory(false)}
          onOpened={(slot) => {
            setView(slot)
            if (operation === 'hide' || operation === 'extract') setOperation(slot === 'original' ? 'hide' : 'extract')
          }}
        />
      )}
    </div>
  )
}

/** Says that an action worked. The result itself stays visible in the workspace. */
function Notice({ text, onDismiss }: { text: string | null; onDismiss: () => void }) {
  useEffect(() => {
    if (!text) return
    const timer = setTimeout(onDismiss, 8000)
    return () => clearTimeout(timer)
  }, [text, onDismiss])
  return (
    <div
      role="status"
      className="min-w-0 max-md:pointer-events-none max-md:fixed max-md:inset-x-3 max-md:bottom-3 max-md:z-30"
    >
      {text && (
        <p className="flex items-center gap-2 rounded border border-good/50 bg-panel px-2.5 py-1 text-good">
          <CircleCheck aria-hidden className="size-4 shrink-0" />
          <span className="min-w-0 truncate max-md:whitespace-normal">{text}</span>
          <button type="button" aria-label="Dismiss message" className="pointer-events-auto rounded p-0.5 hover:bg-raised" onClick={onDismiss}>
            <X aria-hidden className="size-3.5" />
          </button>
        </p>
      )}
    </div>
  )
}

function HeaderButton({
  icon: Icon,
  label,
  pressed,
  className = '',
  onClick,
}: {
  icon: typeof History
  label: string
  pressed?: boolean
  className?: string
  onClick: () => void
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      title={label}
      className={`relative flex items-center gap-2 rounded px-2.5 py-1.5 hover:bg-raised ${pressed ? 'bg-raised' : ''} ${className}`}
    >
      <Icon aria-hidden className="size-4" />
      <span className="max-sm:sr-only">{label}</span>
    </button>
  )
}
