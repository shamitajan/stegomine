import { useCallback, useRef, useState } from 'react'
import { api, ApiError, type ContentPayload, type Difference, type Experiment, type Recipe, type ReportFormat, type RuleChange, type TestPayload, type Trial } from '../api/client'
import { payloadBytes } from '../controls/useCapacity'
import type { Case } from '../workspace/useCase'
import { configuration as makeConfiguration, keyOf, letter, newSeed, SETS, type Configuration } from './configurations'

export interface PlaygroundDraft {
  kind: 'test_data' | 'text' | 'file'
  /** Size of the test data as typed. */
  size: string
  text: string
  file: File | null
  seed: string
  configurations: Configuration[]
}

export type Row = { configuration: Configuration } & (
  | { status: 'waiting' | 'running' | 'stopped' }
  | { status: 'skipped'; message: string }
  | { status: 'done'; trial: Trial }
)

export interface Run {
  imageId: string
  running: boolean
  /** Identifies the inputs, to notice later edits. */
  inputs: string
  seed: string
  payload: ContentPayload | TestPayload
  experiment: Experiment | null
  rows: Row[]
  selected: number | null
  /** Figures that differ from the opened file, or null when there is nothing to compare. */
  differences: Difference[] | null
  /** Results that differ because the rules changed after the file was made. */
  ruleChanges: RuleChange[] | null
  /** The opened file that this run repeats, with its own results. */
  recorded: Recipe | null
}

export type DoneRow = Extract<Row, { status: 'done' }> & { index: number }

/** An exported experiment that the next run repeats. */
export interface OpenedRecipe {
  file: File
  details: Recipe
}

export const draftBytes = (draft: PlaygroundDraft) =>
  draft.kind === 'test_data' ? Number(draft.size) : payloadBytes(draft)

const inputsOf = (draft: PlaygroundDraft) =>
  JSON.stringify([
    draft.kind,
    draft.kind === 'test_data' ? draft.size : draft.kind === 'text' ? draft.text : [draft.file?.name, draft.file?.size, draft.file?.lastModified],
    draft.seed,
    draft.configurations.map(keyOf),
  ])

const payloadOf = (draft: PlaygroundDraft): ContentPayload | TestPayload => {
  if (draft.kind === 'test_data') return { kind: 'test_data', bytes: Number(draft.size), seed: draft.seed }
  return draft.kind === 'text' ? { kind: 'text', text: draft.text } : { kind: 'file', file: draft.file! }
}

/** The configuration list and the latest run. Kept while the user switches between operations. */
export function useExperiment(state: Case) {
  const imageId = state.images.original?.image.id
  const [draft, setDraft] = useState<PlaygroundDraft>(() => ({
    kind: 'test_data', size: '5000', text: '', file: null, seed: newSeed(), configurations: SETS[0]!.make(),
  }))
  const [latest, setLatest] = useState<Run | null>(null)
  const [recipe, setRecipe] = useState<OpenedRecipe | null>(null)
  const abort = useRef<AbortController | null>(null)
  const lastOpened = useRef<string | null>(null)
  // Results belong to one image and disappear with it.
  const run = latest?.imageId === imageId ? latest : null

  const change = useCallback(
    (next: Partial<PlaygroundDraft>) => setDraft((current) => ({ ...current, ...next })),
    [],
  )

  const start = () => {
    if (!imageId) return
    const { signal } = (abort.current = new AbortController())
    const payload = payloadOf(draft)
    const { seed, configurations } = draft
    const update = (next: (current: Run) => Run) => setLatest((current) => current && next(current))
    const setRow = (index: number, row: Row) =>
      update((current) => ({
        ...current,
        rows: current.rows.map((old, i) => (i === index ? row : old)),
        // Show the first result at once, and leave later choices to the user.
        selected: current.selected ?? (row.status === 'done' ? index : null),
      }))

    const previous = latest?.experiment
    if (previous) api.removeExperiment(previous.id).catch(() => {}) // It expires on its own.
    setLatest({
      imageId, running: true, inputs: inputsOf(draft), seed, payload, experiment: null, selected: null,
      differences: null, ruleChanges: null, recorded: recipe?.details ?? null,
      rows: configurations.map((configuration) => ({ configuration, status: 'waiting' })),
    })
    return state.run('experiment', async () => {
      try {
        const experiment = await api.startExperiment(imageId, payload, signal)
        update((current) => ({ ...current, experiment }))
        for (const [index, configuration] of configurations.entries()) {
          setRow(index, { configuration, status: 'running' })
          try {
            const trial = await api.runTrial(experiment.id, configuration, configuration.seed ?? seed, payload, signal)
            setRow(index, { configuration, status: 'done', trial })
          } catch (error) {
            // Only this row is affected when its settings hold too little.
            if (!(error instanceof ApiError && error.code === 'capacity_exceeded')) throw error
            setRow(index, { configuration, status: 'skipped', message: 'Too large' })
          }
        }
        if (recipe) {
          const { differences, rule_changes: ruleChanges } = await api.readRecipe(recipe.file, experiment.id)
          update((current) => ({ ...current, differences, ruleChanges }))
        }
      } catch (error) {
        if (!signal.aborted) throw error
      } finally {
        update((current) => ({
          ...current,
          running: false,
          rows: current.rows.map((row) =>
            row.status === 'waiting' || row.status === 'running'
              ? { configuration: row.configuration, status: 'stopped' }
              : row,
          ),
        }))
      }
    })
  }

  /** Fill in the settings of an exported experiment. A message or file has to be chosen again. */
  const openRecipe = (file: File) =>
    state.run('recipe', async () => {
      const details = await api.readRecipe(file, null)
      const { payload, trials } = details
      const seed = payload.seed ?? trials.find((trial) => trial.seed)?.seed ?? draft.seed
      setRecipe({ file, details })
      change({
        kind: payload.kind,
        ...(payload.kind === 'test_data' ? { size: String(payload.size_bytes) } : {}),
        seed,
        configurations: trials.map(({ settings, seed: own }) => ({
          ...makeConfiguration(settings.channels, settings.planes, settings.placement),
          ...(own && own !== seed ? { seed: own } : {}),
        })),
      })
    })

  const suspect = state.images.suspect?.image
  /** The row whose image is open in the viewer. */
  const opened = run?.rows.findIndex(
    (row) => row.status === 'done' && row.trial.pixels_sha256 === suspect?.embed?.pixels_sha256,
  ) ?? -1

  const open = async (index: number) => {
    const row = run?.rows[index]
    if (!run || row?.status !== 'done') return false
    const { trial } = row
    const done = await state.openResult(letter(index), trial.pixels_sha256, async () => {
      const image = await api.rebuild(run.imageId, trial.settings, trial.seed, run.payload)
      // Results can be made again at any time, so only the latest takes up memory.
      const previous = lastOpened.current
      lastOpened.current = image.id
      if (previous && previous !== imageId) api.remove(previous).catch(() => {})
      return image
    })
    return done
  }

  const row = run?.selected != null ? run.rows[run.selected] : undefined
  return {
    draft,
    change,
    run,
    open,
    recipe,
    openRecipe,
    closeRecipe: () => setRecipe(null),
    save: (format: ReportFormat, fingerprints: boolean) =>
      state.save('export', () => api.exportExperiment(run!.experiment!.id, format, fingerprints)),
    opened: opened < 0 ? null : opened,
    start,
    stop: () => abort.current?.abort(),
    select: (selected: number) => setLatest((current) => current && { ...current, selected }),
    selected: row?.status === 'done' ? { ...row, index: run!.selected! } : null,
    /** The list no longer matches the results. */
    changed: run !== null && run.inputs !== inputsOf(draft),
  }
}

export type ExperimentState = ReturnType<typeof useExperiment>
