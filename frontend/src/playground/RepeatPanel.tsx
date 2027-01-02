import { FileUp, X } from 'lucide-react'
import { Problem, Section } from '../ui/controls'
import { bytes, count } from '../ui/format'
import type { Case } from '../workspace/useCase'
import { RecordedResults } from './RecordedResults'
import type { ExperimentState } from './useExperiment'

/** Opens an exported experiment, fills in its settings and says what else is needed. */
export function RepeatPanel({ state, experiment }: { state: Case; experiment: ExperimentState }) {
  const { recipe, openRecipe, closeRecipe } = experiment
  const image = state.images.original?.image
  const wanted = recipe?.details.image
  const payload = recipe?.details.payload
  const otherImage = image && wanted && image.sha256 !== wanted.sha256
  return (
    <Section title="Repeat an experiment">
      {recipe && wanted && payload ? (
        <>
          <div className="flex items-start gap-2 rounded border border-line bg-ground py-1.5 pr-1 pl-2.5">
            <div className="min-w-0 flex-1">
              <div className="truncate">{recipe.file.name}</div>
              <div className="text-xs text-muted">
                STEGOMINE {recipe.details.tool_version}, file version {recipe.details.format_version}, {new Date(recipe.details.created_at).toLocaleString()}
              </div>
            </div>
            <button
              type="button"
              aria-label={`Close ${recipe.file.name}`}
              onClick={closeRecipe}
              className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink"
            >
              <X aria-hidden className="size-3.5" />
            </button>
          </div>
          <ul className="list-disc space-y-1 pl-4 text-xs text-muted">
            {!image && (
              <li>
                Open the original image {wanted.filename}, {count(wanted.width)} × {count(wanted.height)}.
              </li>
            )}
            {otherImage && (
              <li className="text-ore">
                The open image is another file than {wanted.filename}. The result is the same only if the pixels are equal.
              </li>
            )}
            {payload.kind !== 'test_data' && (
              <li>
                {payload.kind === 'text' ? 'Enter the same message' : 'Choose the same file'} above. It has {bytes(payload.size_bytes)}.
              </li>
            )}
            <li>The settings are filled in. After the run, all figures except time are compared with the file.</li>
          </ul>
          <RecordedResults recipe={recipe.details} />
        </>
      ) : (
        <label className="flex cursor-pointer items-center gap-3 rounded border border-line-strong/60 bg-ground px-3 py-2 hover:bg-raised has-focus-visible:outline-2 has-focus-visible:outline-ore">
          <FileUp aria-hidden className="size-4 shrink-0 text-muted" />
          <span>
            Open exported results
            <span className="block text-xs text-muted">JSON file from the Playground</span>
          </span>
          <input
            type="file"
            accept="application/json,.json"
            aria-label="Open exported results"
            className="sr-only"
            disabled={state.task !== null}
            onChange={(event) => {
              const file = event.target.files?.[0]
              event.target.value = ''
              if (file) void openRecipe(file)
            }}
          />
        </label>
      )}
      {state.problem?.task === 'recipe' && <Problem>{state.problem.message}</Problem>}
    </Section>
  )
}
