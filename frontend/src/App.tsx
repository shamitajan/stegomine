import { History, PanelLeft, PanelRight } from 'lucide-react'
import { useState } from 'react'
import { ExtractForm } from './controls/ExtractForm'
import { HideForm } from './controls/HideForm'
import { ImageSlot } from './controls/ImageSlot'
import { EMPTY_DRAFT, payloadBytes, useCapacity, type HideDraft } from './controls/useCapacity'
import { EvidencePanel } from './evidence/EvidencePanel'
import { Problem, Section, Segmented } from './ui/controls'
import { Viewer, type View } from './viewer/Viewer'
import { HistoryDialog } from './workspace/HistoryDialog'
import { useCase, type Operation, type Slot } from './workspace/useCase'

export function App() {
  const state = useCase()
  const [operation, setOperation] = useState<Operation>('hide')
  const [view, setView] = useState<View>('original')
  const [draft, setDraft] = useState<HideDraft>(EMPTY_DRAFT)
  const [drawer, setDrawer] = useState<'controls' | 'evidence' | null>('controls')
  const [history, setHistory] = useState(false)
  const capacity = useCapacity(state.images.original?.image.id, draft)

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

  const drawerClass = (name: 'controls' | 'evidence') =>
    `scroll-pb-28 overflow-y-auto bg-panel max-lg:absolute max-lg:inset-y-0 max-lg:z-10 max-lg:w-[min(320px,88vw)] max-lg:shadow-2xl ${
      drawer === name ? '' : 'max-lg:hidden'
    }`

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-line bg-panel px-4 py-2.5">
        <img src="/favicon.svg" alt="" className="size-6" />
        <h1 className="text-[15px] font-semibold tracking-wide">STEGOMINE</h1>
        <p className="text-muted max-md:hidden">Hide in Plain Sight. Discover What Lies Beneath.</p>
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
          <Problem>{state.problem.message}</Problem>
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
              ]}
              onChange={setOperation}
            />
          </div>
          {operation === 'hide' ? (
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
          ) : (
            <ExtractForm key={suspectId ?? 'none'} state={state} />
          )}
        </aside>

        <Viewer state={state} view={view} onView={setView} />

        <aside aria-label="Evidence" className={`${drawerClass('evidence')} border-l border-line max-lg:right-0 lg:w-80 lg:shrink-0`}>
          <EvidencePanel state={state} operation={operation} capacity={capacity} payloadSize={payloadBytes(draft)} />
        </aside>
      </main>

      {history && (
        <HistoryDialog
          state={state}
          onClose={() => setHistory(false)}
          onOpened={(slot) => {
            setView(slot)
            setOperation(slot === 'original' ? 'hide' : 'extract')
          }}
        />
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
