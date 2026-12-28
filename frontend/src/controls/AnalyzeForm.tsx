import { FileJson, FileText } from 'lucide-react'
import { Button, Field, Problem, Section, Segmented } from '../ui/controls'
import { comparisonBlocker, suspectName, type Case, type Slot } from '../workspace/useCase'

export function AnalyzeForm({ state, onAnalyzed }: { state: Case; onAnalyzed: () => void }) {
  const { images, task, problem } = state
  const target: Slot = images[state.active] ? state.active : images.original ? 'original' : 'suspect'
  const evidence = images[target]
  const analyzed = Boolean(evidence?.analysis)
  // A report compares the examined image with its original, never the original with itself.
  const compared = target === 'suspect' && !comparisonBlocker(images)

  const report = (format: 'html' | 'json') =>
    void state.report(evidence!.image.id, compared ? images.original!.image.id : null, format)

  return (
    <>
      <Section title="Analysis">
        <Field label="Image to analyze">
          <Segmented
            label="Image to analyze"
            value={target}
            options={[
              { value: 'original', label: 'Original', disabled: images.original ? undefined : 'No original image is open.' },
              { value: 'suspect', label: suspectName(images), disabled: images.suspect ? undefined : 'No stego or suspected image is open.' },
            ]}
            onChange={state.setActive}
          />
        </Field>
        {problem?.task === 'analyze' && <Problem>{problem.message}</Problem>}
        <Button
          tone={analyzed ? 'plain' : 'primary'}
          className="w-full"
          busy={task === 'analyze'}
          disabled={!evidence || analyzed || task !== null}
          onClick={async () => {
            if (await state.analyze(target)) onAnalyzed()
          }}
        >
          {task === 'analyze' ? 'Analyzing' : analyzed ? 'Analysis complete' : 'Analyze image'}
        </Button>
        <p className="text-xs text-muted">
          {evidence
            ? 'Measures color channels, lowest bits and file contents. The results are indicators, not proof.'
            : 'Open an image above to analyze it.'}
        </p>
      </Section>

      {analyzed && (
        <Section title="Forensic report">
          <p className="text-xs text-muted">
            {compared
              ? 'Covers this image and its comparison with the original.'
              : target === 'suspect'
                ? 'Covers this image only. Open an original of the same size to include a comparison.'
                : 'Covers the original image only.'}{' '}
            Payload contents and passwords are never included.
          </p>
          {problem?.task === 'report' && <Problem>{problem.message}</Problem>}
          <div className="grid grid-cols-2 gap-2">
            <Button disabled={task !== null} onClick={() => report('html')}>
              <FileText aria-hidden className="size-4" />
              Save as HTML
            </Button>
            <Button disabled={task !== null} onClick={() => report('json')}>
              <FileJson aria-hidden className="size-4" />
              Save as JSON
            </Button>
          </div>
        </Section>
      )}
    </>
  )
}
