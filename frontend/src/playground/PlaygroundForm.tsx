import { Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { ChannelPicker } from '../controls/ChannelPicker'
import { PayloadContent } from '../controls/PayloadContent'
import { Button, Field, inputClass, Problem, Section, Segmented } from '../ui/controls'
import { bytes, count, describeSettings, percent } from '../ui/format'
import type { Case } from '../workspace/useCase'
import { configuration, keyOf, letter, MAX_PLANES, newSeed, SETS, type Configuration } from './configurations'
import { RepeatPanel } from './RepeatPanel'
import { useCapacities } from './useCapacities'
import { draftBytes, type ExperimentState } from './useExperiment'

/** Measured on an ordinary computer: about a quarter of a second per megapixel and configuration. */
const SECONDS_PER_MEGAPIXEL = 0.25

function blocker(
  { limits, images }: Case,
  { draft }: ExperimentState,
  capacityOf: (item: Configuration) => number | undefined,
): string | null {
  const { kind, configurations } = draft
  const size = draftBytes(draft)
  if (!images.original) return 'Open an original image first.'
  if (kind === 'text' && !draft.text) return 'Enter a message to hide.'
  if (kind === 'file' && !draft.file) return 'Choose a file to hide.'
  if (kind === 'test_data' && !(Number.isInteger(size) && size > 0)) return 'Enter a size of at least 1 byte.'
  if (limits && kind === 'text' && size > limits.max_text_bytes)
    return 'This message is too long. Use a file instead.'
  if (limits && size > limits.max_payload_bytes) return `The payload can be up to ${bytes(limits.max_payload_bytes)}.`
  if (!/^[0-9a-f]{16}$/.test(draft.seed)) return 'The seed must have 16 characters from 0 to 9 and a to f.'
  if (!configurations.length) return 'Add a configuration first.'
  const keys = configurations.map(keyOf)
  const copy = keys.findIndex((key, index) => keys.indexOf(key) < index)
  if (copy > 0) return `${letter(copy)} is the same as ${letter(keys.indexOf(keys[copy]!))}. Change or remove one.`
  if (configurations.every((item) => (capacityOf(item) ?? Infinity) < size))
    return 'The payload is too large for every configuration.'
  return null
}

export function PlaygroundForm({
  state,
  experiment,
  onStarted,
}: {
  state: Case
  experiment: ExperimentState
  onStarted: () => void
}) {
  const { draft, change, run } = experiment
  const { configurations } = draft
  const [editing, setEditing] = useState<number | null>(null)
  const [message, setMessage] = useState('')
  const image = state.images.original?.image
  const filename = { text: '', file: 'payload.bin', test_data: 'test-data.bin' }[draft.kind]
  const capacityOf = useCapacities(image?.id, configurations, filename)
  const maximum = state.limits?.max_trials ?? 12
  const size = draftBytes(draft)
  const reason = blocker(state, experiment, capacityOf)
  const running = run?.running ?? false
  const finished = run?.rows.filter((row) => row.status === 'done' || row.status === 'skipped').length ?? 0
  const seconds = image
    ? (image.width * image.height * configurations.length * SECONDS_PER_MEGAPIXEL) / 1e6
    : 0

  const setList = (next: Configuration[]) => {
    setMessage('')
    change({ configurations: next })
  }
  const edit = (id: number, next: Partial<Configuration>) =>
    setList(
      configurations.map((item) => {
        if (item.id !== id) return item
        const changed = { ...item, ...next }
        return { ...changed, bits: changed.planes.length }
      }),
    )
  const addSet = (made: Configuration[]) => {
    const known = new Set(configurations.map(keyOf))
    const fresh = made.filter((item) => !known.has(keyOf(item)))
    const added = fresh.slice(0, maximum - configurations.length)
    setList([...configurations, ...added])
    if (!fresh.length) setMessage('All of these are in the list already.')
    else if (added.length < fresh.length)
      setMessage(`Added ${added.length} of ${fresh.length}. The list holds up to ${maximum}.`)
  }
  const addOne = () => {
    const last = configurations.at(-1)
    const item = configuration(last?.channels ?? 'RGB', last?.planes ?? [0], last?.placement ?? 'scattered')
    setList([...configurations, item])
    setEditing(item.id)
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        if (reason || state.task) return
        void experiment.start()
        onStarted()
      }}
    >
      <Section title="Payload">
        {image?.color_mode === 'palette' && (
          <p className="text-xs text-muted">
            The original image uses a color palette, so its pixel tests give no result. The results are RGB images, and
            their few colors alone can raise an alarm. Use an RGB original to compare the tests.
          </p>
        )}
        <Segmented
          label="Payload for experiments"
          value={draft.kind}
          options={[
            { value: 'test_data', label: 'Test data' },
            { value: 'text', label: 'Message' },
            { value: 'file', label: 'File' },
          ]}
          onChange={(kind) => change({ kind })}
        />
        {draft.kind === 'test_data' ? (
          <Field label="Size in bytes" hint="Random-looking bytes made from the seed, so a run can be repeated.">
            <input
              type="number"
              aria-label="Size in bytes"
              min={1}
              max={state.limits?.max_payload_bytes}
              value={draft.size}
              onChange={(event) => change({ size: event.target.value })}
              className={inputClass}
            />
          </Field>
        ) : (
          <>
            <PayloadContent kind={draft.kind} text={draft.text} file={draft.file} limits={state.limits} onChange={change} />
            <p className="text-xs text-muted">
              Hidden without encryption here. Encryption makes every result different, even with the same seed.
            </p>
          </>
        )}
      </Section>

      <Section title={`Configurations, ${configurations.length} of ${maximum}`}>
        <ul className="space-y-1.5">
          {configurations.map((item, index) => (
            <ConfigurationItem
              key={item.id}
              name={letter(index)}
              item={item}
              size={size}
              capacity={capacityOf(item)}
              open={editing === item.id}
              onToggle={() => setEditing(editing === item.id ? null : item.id)}
              onChange={(next) => edit(item.id, next)}
              onRemove={() => setList(configurations.filter((other) => other !== item))}
            />
          ))}
        </ul>
        <Button className="w-full" disabled={configurations.length >= maximum} onClick={addOne}>
          <Plus aria-hidden className="size-4" />
          Add configuration
        </Button>
        <Field label="Add a set">
          <div className="grid grid-cols-2 gap-1.5">
            {SETS.map(({ name, make }) => (
              <Button key={name} className="px-1!" disabled={configurations.length >= maximum} onClick={() => addSet(make())}>
                {name}
              </Button>
            ))}
          </div>
        </Field>
        <p role="status" className="text-xs text-muted empty:hidden">
          {message}
        </p>
        <Field label="Seed" hint="Decides scattered positions and test data. The same seed gives the same images.">
          <div className="flex gap-1.5">
            <input
              aria-label="Seed"
              value={draft.seed}
              maxLength={16}
              spellCheck={false}
              autoComplete="off"
              onChange={(event) => change({ seed: event.target.value.toLowerCase() })}
              className={`${inputClass} font-mono`}
            />
            <Button aria-label="New seed" title="New seed" onClick={() => change({ seed: newSeed() })}>
              <RefreshCw aria-hidden className="size-4" />
            </Button>
          </div>
        </Field>
      </Section>

      <RepeatPanel state={state} experiment={experiment} />

      <div className="sticky bottom-0 space-y-2 border-t border-line bg-panel px-4 py-3">
        {state.problem?.task === 'experiment' && <Problem>{state.problem.message}</Problem>}
        {running ? (
          // A key, so that a double click on Run cannot press Stop as well.
          <Button key="stop" className="w-full" onClick={experiment.stop}>
            Stop
          </Button>
        ) : (
          <Button key="run" type="submit" tone="primary" className="w-full" disabled={reason !== null || state.task !== null}>
            {configurations.length === 1 ? 'Run 1 configuration' : `Run ${configurations.length} configurations`}
          </Button>
        )}
        <p className="text-xs text-muted" aria-live="polite">
          {running
            ? `${finished} of ${run!.rows.length} finished`
            : (reason ??
              (seconds >= 20
                ? `This is a large image. The run may take ${seconds < 90 ? 'about a minute' : `${Math.round(seconds / 60)} minutes`} or longer. You can stop it.`
                : `Hides ${count(size)} ${size === 1 ? 'byte' : 'bytes'} once per configuration. No image is saved.`))}
        </p>
      </div>
    </form>
  )
}

function ConfigurationItem({
  name,
  item,
  size,
  capacity,
  open,
  onToggle,
  onChange,
  onRemove,
}: {
  name: string
  item: Configuration
  size: number
  capacity: number | undefined
  open: boolean
  onToggle: () => void
  onChange: (next: Partial<Configuration>) => void
  onRemove: () => void
}) {
  const tooLarge = capacity !== undefined && size > capacity
  const togglePlane = (plane: number) => {
    const planes = [7, 6, 5, 4, 3, 2, 1, 0].filter((p) => item.planes.includes(p) !== (p === plane))
    if (planes.length && planes.length <= MAX_PLANES) onChange({ planes })
  }
  return (
    <li className={`rounded border ${open ? 'border-line-strong' : 'border-line'} bg-ground`}>
      <div className="flex items-center">
        <button
          type="button"
          aria-expanded={open}
          onClick={onToggle}
          className="flex min-w-0 flex-1 items-center gap-2 rounded px-2.5 py-1.5 text-left hover:bg-raised"
        >
          <span className="sr-only">Edit</span>
          <span className="font-semibold text-ore">{name}</span>
          <span title={describeSettings(item)} className="min-w-0 flex-1 truncate">{describeSettings(item)}</span>
          {capacity !== undefined && size > 0 && (
            <span className={`text-xs tabular-nums ${tooLarge ? 'text-bad' : 'text-muted'}`}>
              {tooLarge ? 'Too large' : percent(size, capacity)}
            </span>
          )}
          <Pencil aria-hidden className="size-3.5 shrink-0 text-muted" />
        </button>
        <button
          type="button"
          aria-label={`Remove ${name}`}
          onClick={onRemove}
          className="mr-1 rounded p-1.5 text-muted hover:bg-raised hover:text-ink"
        >
          <Trash2 aria-hidden className="size-3.5" />
        </button>
      </div>
      {open && (
        <div role="group" aria-label={`Settings of ${name}`} className="space-y-3 border-t border-line p-2.5">
          <Field label="Color channels">
            <ChannelPicker value={item.channels} onChange={(channels) => onChange({ channels })} />
          </Field>
          <Field label="Bit planes" hint={`Up to ${MAX_PLANES}. Plane 0 is the lowest bit. Higher planes change colors more.`}>
            <div className="grid grid-cols-8 gap-1">
              {[7, 6, 5, 4, 3, 2, 1, 0].map((plane) => {
                const on = item.planes.includes(plane)
                const full = !on && item.planes.length >= MAX_PLANES
                return (
                  <label
                    key={plane}
                    className={`relative rounded border py-1 text-center has-focus-visible:outline-2 has-focus-visible:outline-ore ${
                      on ? 'border-ore bg-raised font-medium' : 'border-line text-muted'
                    } ${full ? 'opacity-45' : 'cursor-pointer'}`}
                  >
                    <input
                      type="checkbox"
                      aria-label={`Plane ${plane}`}
                      className="absolute inset-0 cursor-[inherit] opacity-0"
                      checked={on}
                      disabled={full}
                      onChange={() => togglePlane(plane)}
                    />
                    {plane}
                  </label>
                )
              })}
            </div>
          </Field>
          {item.seed && item.placement === 'scattered' && (
            <p className="text-xs text-muted">
              Uses its own seed from the opened file: <code className="font-mono">{item.seed}</code>
            </p>
          )}
          <Field label="Placement">
            <Segmented
              label={`Placement of ${name}`}
              value={item.placement}
              options={[
                { value: 'sequential', label: 'Sequential' },
                { value: 'scattered', label: 'Scattered' },
              ]}
              onChange={(placement) => onChange({ placement })}
            />
          </Field>
        </div>
      )}
    </li>
  )
}
