import { useCallback, useEffect, useState } from 'react'
import { api, ApiError, type Detection, type HideRequest, type ImageInfo, type Limits, type Recovered } from '../api/client'

export type Slot = 'original' | 'suspect'
export type Operation = 'hide' | 'extract'
export type Task = 'upload-original' | 'upload-suspect' | 'hide' | 'extract'

export interface Evidence {
  image: ImageInfo
  detection: Detection
}

const messageOf = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Something went wrong. Try again.'

/** One investigation: up to two images and everything learned about them. */
export function useCase() {
  const [limits, setLimits] = useState<Limits | null>(null)
  const [images, setImages] = useState<Record<Slot, Evidence | null>>({ original: null, suspect: null })
  const [active, setActive] = useState<Slot>('original')
  const [recovered, setRecovered] = useState<Recovered | null>(null)
  const [task, setTask] = useState<Task | null>(null)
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
      }),
    [images.original, place, run],
  )

  const extract = useCallback(
    (password: string | null, index: number) => {
      setRecovered(null)
      return run('extract', async () => {
        if (!images.suspect) return
        setRecovered(await api.extract(images.suspect.image.id, password, index))
      })
    },
    [images.suspect, run],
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
    limits, images, active, setActive, recovered, task, problem,
    upload, open, close: (slot: Slot) => place(slot, null), hide, extract, forget,
  }
}

export type Case = ReturnType<typeof useCase>
