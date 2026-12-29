import { useCallback, useEffect, useState } from 'react'
import { api, ApiError, type Analysis, type Detection, type HideRequest, type ImageInfo, type Limits, type Recovered, type ReportFormat } from '../api/client'
import { saveBlob } from '../ui/save'

export type Slot = 'original' | 'suspect'
export type Operation = 'hide' | 'extract' | 'analyze' | 'playground'
export type Task = 'upload-original' | 'upload-suspect' | 'hide' | 'extract' | 'analyze' | 'report' | 'experiment' | 'open-result' | 'export' | 'recipe'

export interface Evidence {
  image: ImageInfo
  detection: Detection
  analysis?: Analysis
}

export const messageOf = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Something went wrong. Try again.'

/** One investigation: up to two images and everything learned about them. */
export function useCase() {
  const [limits, setLimits] = useState<Limits | null>(null)
  const [images, setImages] = useState<Record<Slot, Evidence | null>>({ original: null, suspect: null })
  const [active, setActive] = useState<Slot>('original')
  const [recovered, setRecovered] = useState<Recovered | null>(null)
  const [task, setTask] = useState<Task | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [problem, setProblem] = useState<{ task: Task | 'start'; message: string } | null>(null)

  useEffect(() => {
    api.health().then(setLimits, (error) => setProblem({ task: 'start', message: messageOf(error) }))
  }, [])

  const place = useCallback((slot: Slot, evidence: Evidence | null) => {
    setImages((current) => ({ ...current, [slot]: evidence }))
    if (slot === 'suspect') setRecovered(null)
    if (evidence) setActive(slot)
  }, [])

  const run = useCallback(async (name: Task, action: () => Promise<void>): Promise<boolean> => {
    setTask(name)
    setProblem(null)
    setNotice(null)
    try {
      await action()
      return true
    } catch (error) {
      setProblem({ task: name, message: messageOf(error) })
      return false
    } finally {
      setTask(null)
    }
  }, [])

  const open = useCallback(
    (slot: Slot, image: ImageInfo) =>
      run(`upload-${slot}`, async () => place(slot, { image, detection: await api.detect(image.id) })),
    [place, run],
  )

  const upload = useCallback(
    (slot: Slot, file: File) =>
      run(`upload-${slot}`, async () => {
        if (limits && file.size > limits.max_image_bytes) {
          throw new ApiError('image_too_large', 'The image file is too large.')
        }
        const image = await api.upload(file)
        place(slot, { image, detection: await api.detect(image.id) })
      }),
    [limits, place, run],
  )

  const hide = useCallback(
    (request: HideRequest) =>
      run('hide', async () => {
        if (!images.original) return
        const image = await api.hide(images.original.image.id, request)
        place('suspect', { image, detection: await api.detect(image.id) })
        setNotice(`Payload hidden in ${image.filename}. The original image is unchanged.`)
      }),
    [images.original, place, run],
  )

  /** Open the image of a playground result. The hash proves that it is the image that was measured. */
  const openResult = useCallback(
    (name: string, expectedHash: string, make: () => Promise<ImageInfo>) =>
      run('open-result', async () => {
        const image = await make()
        if (image.embed?.pixels_sha256 !== expectedHash) {
          await api.remove(image.id).catch(() => {})
          throw new ApiError('result_changed', 'The image differs from the measured one. Run the experiment again.')
        }
        place('suspect', { image, detection: await api.detect(image.id) })
        setNotice(`Result ${name} is open as ${image.filename}.`)
      }),
    [place, run],
  )

  const extract = useCallback(
    (password: string | null, index: number) => {
      setRecovered(null)
      return run('extract', async () => {
        if (!images.suspect) return
        setRecovered(await api.extract(images.suspect.image.id, password, index))
        setNotice('Payload recovered.')
      })
    },
    [images.suspect, run],
  )

  const analyze = useCallback(
    (slot: Slot) =>
      run('analyze', async () => {
        const id = images[slot]?.image.id
        if (!id) return
        const analysis = await api.analyze(id)
        setImages((current) => {
          const evidence = current[slot]
          return evidence?.image.id === id ? { ...current, [slot]: { ...evidence, analysis } } : current
        })
        setNotice(`Analysis of ${images[slot]!.image.filename} is complete.`)
      }),
    [images, run],
  )

  const save = useCallback(
    (task: 'report' | 'export', make: () => Promise<{ name: string; blob: Blob }>) =>
      run(task, async () => {
        const { name, blob } = await make()
        saveBlob(blob, name)
        setNotice(`${task === 'report' ? 'Report' : 'Export'} ${name} is ready.`)
      }),
    [run],
  )

  const report = useCallback(
    (id: string, originalId: string | null, format: ReportFormat) =>
      save('report', () => api.report(id, originalId, format)),
    [save],
  )

  /** Forget an image that was removed from the session. */
  const forget = useCallback(
    (id: string) => {
      for (const slot of ['original', 'suspect'] as const) {
        if (images[slot]?.image.id === id) place(slot, null)
      }
    },
    [images, place],
  )

  return {
    limits, notice, dismissNotice: useCallback(() => setNotice(null), []), images, active, setActive, recovered, task, problem,
    upload, open, close: (slot: Slot) => place(slot, null), hide, extract, analyze, report, save, forget, run, openResult,
  }
}

export type Case = ReturnType<typeof useCase>

/** Why the two open images cannot be compared, or undefined when they can. */
export function comparisonBlocker(images: Case['images']): string | undefined {
  const original = images.original?.image
  const suspect = images.suspect?.image
  if (!original || !suspect) return 'Open both images to compare them.'
  if (original.width !== suspect.width || original.height !== suspect.height)
    return 'The images must be the same size to compare them.'
}

/** What to call the examined image. "Stego" is a conclusion, so it needs a payload that was found. */
export const suspectName = (images: Case['images']) =>
  images.suspect && images.suspect.detection.status !== 'found' ? 'Suspected' : 'Stego'
