import { Maximize, Minus, Plus } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { api, type ImageInfo } from '../api/client'
import { Segmented } from '../ui/controls'
import type { Case, Slot } from '../workspace/useCase'

export type View = Slot | 'side' | 'slider'

interface Transform {
  scale: number
  x: number
  y: number
}

const clampScale = (scale: number) => Math.min(64, Math.max(0.02, scale))

export function Viewer({ state, view, onView }: { state: Case; view: View; onView: (view: View) => void }) {
  const original = state.images.original?.image
  const suspect = state.images.suspect?.image
  const cannotCompare =
    !original || !suspect
      ? 'Open both images to compare them.'
      : original.width !== suspect.width || original.height !== suspect.height
        ? 'The images must be the same size to compare them.'
        : undefined
  const shown: View = (view === 'side' || view === 'slider') && cannotCompare ? state.active : view

  const stage = useRef<HTMLDivElement>(null)
  const [transform, setTransform] = useState<Transform>({ scale: 1, x: 0, y: 0 })
  const [fitted, setFitted] = useState(true)
  const [split, setSplit] = useState(50)
  const drag = useRef<{ x: number; y: number } | null>(null)

  const reference = shown === 'suspect' ? suspect : (original ?? suspect)
  const width = reference?.width ?? 0
  const height = reference?.height ?? 0

  // Keep the image fitted while the window or layout changes, until the user zooms.
  useEffect(() => {
    const element = stage.current
    if (!element || !width || !fitted) return
    const fit = () => {
      const pane = element.clientWidth / (shown === 'side' ? 2 : 1)
      const scale = clampScale(Math.min((pane - 32) / width, (element.clientHeight - 32) / height, 8))
      setTransform({ scale, x: (pane - width * scale) / 2, y: (element.clientHeight - height * scale) / 2 })
    }
    fit()
    const observer = new ResizeObserver(fit)
    observer.observe(element)
    return () => observer.disconnect()
  }, [width, height, shown, fitted])

  const zoomAt = (factor: number, x: number, y: number) => {
    setFitted(false)
    setTransform((t) => {
      const scale = clampScale(t.scale * factor)
      const ratio = scale / t.scale
      return { scale, x: x - (x - t.x) * ratio, y: y - (y - t.y) * ratio }
    })
  }

  const zoomCenter = (factor: number) => {
    const element = stage.current
    if (element) zoomAt(factor, element.clientWidth / (shown === 'side' ? 4 : 2), element.clientHeight / 2)
  }

  // React attaches wheel listeners as passive, which cannot stop the page from scrolling.
  useEffect(() => {
    const element = stage.current
    if (!element) return
    const onWheel = (event: WheelEvent) => {
      event.preventDefault()
      const box = element.getBoundingClientRect()
      const pane = shown === 'side' ? box.width / 2 : box.width
      zoomAt(Math.exp(-event.deltaY * 0.0015), (event.clientX - box.left) % pane, event.clientY - box.top)
    }
    element.addEventListener('wheel', onWheel, { passive: false })
    return () => element.removeEventListener('wheel', onWheel)
  }, [shown])

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 || event.target instanceof HTMLInputElement) return
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY }
  }
  const onPointerMove = (event: PointerEvent) => {
    const from = drag.current
    if (!from) return
    const dx = event.clientX - from.x
    const dy = event.clientY - from.y
    drag.current = { x: event.clientX, y: event.clientY }
    setFitted(false)
    setTransform((t) => ({ ...t, x: t.x + dx, y: t.y + dy }))
  }
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.target instanceof HTMLInputElement) return
    const pan = { ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40] }[event.key]
    if (event.key === '+' || event.key === '=') zoomCenter(1.25)
    else if (event.key === '-') zoomCenter(0.8)
    else if (event.key === '0') setFitted(true)
    else if (pan) {
      setFitted(false)
      setTransform((t) => ({ ...t, x: t.x + pan[0]!, y: t.y + pan[1]! }))
    } else return
    event.preventDefault()
  }

  const picture = (image: ImageInfo, alt: string) => (
    <img
      key={image.id}
      src={api.fileUrl(image.id)}
      alt={`${alt}: ${image.filename}`}
      draggable={false}
      className="checkerboard absolute top-0 left-0 max-w-none origin-top-left select-none"
      style={{
        width: image.width,
        height: image.height,
        transform: `translate(${transform.x}px, ${transform.y}px) scale(${transform.scale})`,
        imageRendering: transform.scale >= 2 ? 'pixelated' : 'auto',
      }}
    />
  )
  const tag = (text: string, side: 'left' | 'right') => (
    <span
      className={`pointer-events-none absolute top-3 rounded bg-ground/85 px-2 py-1 text-xs ${side === 'left' ? 'left-3' : 'right-3'}`}
    >
      {text}
    </span>
  )

  const single = shown === 'original' ? original : shown === 'suspect' ? suspect : undefined
  const noImage = shown === 'original' ? 'No original image is open.' : 'No stego or suspected image is open.'

  return (
    <section aria-label="Image viewer" className="flex min-h-0 min-w-0 flex-1 flex-col bg-ground">
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-panel px-3 py-2">
        <div className="min-w-0 overflow-x-auto">
          <Segmented
            label="View"
            value={shown}
            options={[
              { value: 'original', label: 'Original' },
              { value: 'suspect', label: 'Stego' },
              { value: 'side', label: 'Side by side', disabled: cannotCompare },
              { value: 'slider', label: 'Slider', disabled: cannotCompare },
            ]}
            onChange={(next) => {
              if (next === 'original' || next === 'suspect') state.setActive(next)
              onView(next)
            }}
          />
        </div>
        <div className="ml-auto flex items-center gap-1">
          <IconButton label="Zoom out" onClick={() => zoomCenter(0.8)} icon={Minus} disabled={!reference} />
          <output aria-label="Zoom level" className="w-14 text-center font-mono text-xs">
            {reference ? `${Math.round(transform.scale * 100)}%` : ''}
          </output>
          <IconButton label="Zoom in" onClick={() => zoomCenter(1.25)} icon={Plus} disabled={!reference} />
          <IconButton label="Fit to window" onClick={() => setFitted(true)} icon={Maximize} disabled={!reference} />
        </div>
      </div>

      <div
        ref={stage}
        tabIndex={0}
        role="group"
        aria-label="Image area. Use plus and minus to zoom, arrow keys to move and 0 to fit."
        className="relative min-h-0 flex-1 cursor-grab touch-none overflow-hidden focus-visible:-outline-offset-2 active:cursor-grabbing"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
        onKeyDown={onKeyDown}
      >
        {single && picture(single, shown === 'original' ? 'Original' : 'Stego')}
        {!single && shown !== 'side' && shown !== 'slider' && (
          <p className="absolute inset-0 grid place-items-center p-6 text-center text-muted">{noImage}</p>
        )}
        {shown === 'side' && original && suspect && (
          <div className="absolute inset-0 grid grid-cols-2">
            <div className="relative overflow-hidden border-r border-line-strong">
              {picture(original, 'Original')}
              {tag('Original', 'left')}
            </div>
            <div className="relative overflow-hidden">
              {picture(suspect, 'Stego')}
              {tag('Stego', 'right')}
            </div>
          </div>
        )}
        {shown === 'slider' && original && suspect && (
          <>
            {picture(suspect, 'Stego')}
            <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}>
              <div className="absolute inset-0 bg-ground" />
              {picture(original, 'Original')}
            </div>
            <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-ore" style={{ left: `${split}%` }} />
            {tag('Original', 'left')}
            {tag('Stego', 'right')}
            <input
              type="range"
              aria-label="Comparison position"
              min={0}
              max={100}
              step={0.5}
              value={split}
              onChange={(event) => setSplit(Number(event.target.value))}
              className="absolute bottom-4 left-1/2 w-2/3 -translate-x-1/2 accent-ore"
            />
          </>
        )}
      </div>
    </section>
  )
}

function IconButton({
  label,
  icon: Icon,
  ...rest
}: {
  label: string
  icon: typeof Plus
  onClick: () => void
  disabled: boolean
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...rest}
      className="rounded p-1.5 text-muted hover:bg-raised hover:text-ink disabled:opacity-45"
    >
      <Icon aria-hidden className="size-4" />
    </button>
  )
}
