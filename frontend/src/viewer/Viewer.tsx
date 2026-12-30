import { ImagePlus, LoaderCircle, Maximize, Minus, Plus } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react'
import { api, type DifferenceMode, type ImageInfo, type Quality } from '../api/client'
import { Segmented } from '../ui/controls'
import { comparisonBlocker, suspectName, type Case, type Slot } from '../workspace/useCase'
import { describeDifference, describeLens, NO_LENS, type Lens } from './lens'
import { PixelReadout } from './PixelReadout'
import type { Position } from './usePixels'

export type View = Slot | 'side' | 'slider' | 'difference'

interface Transform {
  scale: number
  x: number
  y: number
}

const clampScale = (scale: number) => Math.min(64, Math.max(0.02, scale))

interface Props {
  state: Case
  view: View
  onView: (view: View) => void
  lens: Lens
  onLens: (lens: Lens) => void
  comparison: Quality | null
}

export function Viewer({ state, view, onView, lens: wanted, onLens, comparison }: Props) {
  const original = state.images.original?.image
  const suspect = state.images.suspect?.image
  const cannotCompare = comparisonBlocker(state.images)
  const shown: View = view !== 'original' && view !== 'suspect' && cannotCompare ? state.active : view

  const stage = useRef<HTMLDivElement>(null)
  const [transform, setTransform] = useState<Transform>({ scale: 1, x: 0, y: 0 })
  const [fitted, setFitted] = useState(true)
  const [split, setSplit] = useState(50)
  const [mode, setMode] = useState<DifferenceMode>('changed')
  const [pixel, setPixel] = useState<Position | null>(null)
  const drag = useRef<{ x: number; y: number } | null>(null)

  const suspectLabel = suspectName(state.images)
  const [over, setOver] = useState(false)
  /** The slot that a dropped file would fill. Comparisons show two images, so they take none. */
  const target: Slot | null = shown === 'original' || shown === 'suspect' ? shown : null

  const reference = shown === 'suspect' ? suspect : (original ?? suspect)
  const visible = shown === 'side' || shown === 'slider' ? [original, suspect] : [reference]
  const transparent = visible.every((image) => image?.has_alpha)
  // A chosen transparency view waits until an image with transparency is shown again.
  const lens: Lens = wanted.channel === 'A' && !transparent ? { ...wanted, channel: 'RGB' } : wanted
  const width = reference?.width ?? 0
  const height = reference?.height ?? 0

  // Keep the image fitted while the window or layout changes, until the user zooms.
  // This runs before painting, so a new layout never appears at the old scale.
  useLayoutEffect(() => {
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
  /** The image pixel at a point of the stage, or null outside the image. */
  const pixelAt = (x: number, y: number, t = transform): Position | null => {
    const position = { x: Math.floor((x - t.x) / t.scale), y: Math.floor((y - t.y) / t.scale) }
    return position.x >= 0 && position.y >= 0 && position.x < width && position.y < height ? position : null
  }

  const onPointerMove = (event: PointerEvent) => {
    const from = drag.current
    if (!from) {
      const box = stage.current!.getBoundingClientRect()
      const pane = shown === 'side' ? box.width / 2 : box.width
      const next = pixelAt((event.clientX - box.left) % pane, event.clientY - box.top)
      if (next?.x !== pixel?.x || next?.y !== pixel?.y) setPixel(next)
      return
    }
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
      const moved = { ...transform, x: transform.x + pan[0]!, y: transform.y + pan[1]! }
      setTransform(moved)
      // Without a pointer, the values shown are those at the center.
      const element = stage.current!
      setPixel(pixelAt(element.clientWidth / (shown === 'side' ? 4 : 2), element.clientHeight / 2, moved))
    } else return
    event.preventDefault()
  }

  const lensed = lens.channel !== NO_LENS.channel || lens.plane !== NO_LENS.plane
  const picture = (image: ImageInfo, alt: string, src?: string) => (
    <Picture
      key={image.id}
      src={src ?? (lensed ? api.viewUrl(image.id, lens.channel, lens.plane) : api.fileUrl(image.id))}
      alt={src ? alt : `${alt}: ${image.filename}`}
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
      className={`pointer-events-none absolute top-3 z-1 max-w-[45%] truncate rounded bg-ground/85 px-2 py-1 text-xs ${side === 'left' ? 'left-3' : 'right-3'}`}
    >
      {text}
    </span>
  )

  const caption = !reference ? null : shown === 'difference' ? describeDifference(mode, comparison) : describeLens(lens)
  const single = shown === 'original' ? original : shown === 'suspect' ? suspect : undefined

  return (
    <section aria-label="Image viewer" className="flex min-h-0 min-w-0 flex-1 flex-col bg-ground">
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-panel px-3 py-2">
        <div className="min-w-0 overflow-x-auto">
          <Segmented
            label="View"
            value={shown}
            options={[
              { value: 'original', label: 'Original' },
              { value: 'suspect', label: suspectLabel },
              { value: 'side', label: 'Side by side', disabled: cannotCompare },
              { value: 'slider', label: 'Slider', disabled: cannotCompare },
              { value: 'difference', label: 'Difference', disabled: cannotCompare },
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

      {reference && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-panel px-3 py-2">
          {shown === 'difference' ? (
            <Segmented
              label="Difference display"
              value={mode}
              options={[
                { value: 'changed', label: 'Changed pixels' },
                { value: 'amplified', label: 'Amplified difference' },
              ]}
              onChange={setMode}
            />
          ) : (
            <>
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted">Channel</span>
                <Segmented
                  label="Channel"
                  value={lens.channel}
                  options={[
                    { value: 'RGB', label: 'RGB', name: 'All channels' },
                    { value: 'R', label: 'R', name: 'Red channel' },
                    { value: 'G', label: 'G', name: 'Green channel' },
                    { value: 'B', label: 'B', name: 'Blue channel' },
                    ...(transparent ? [{ value: 'A' as const, label: 'A', name: 'Transparency channel' }] : []),
                  ]}
                  onChange={(channel) => onLens({ ...lens, channel })}
                />
              </div>
              <div className="flex min-w-0 items-center gap-2">
                <span className="text-xs whitespace-nowrap text-muted">Bit plane</span>
                <div className="min-w-0 overflow-x-auto">
                  <Segmented
                    label="Bit plane"
                    value={lens.plane ?? -1}
                    options={[
                      { value: -1, label: 'All', name: 'All bits' },
                      ...[7, 6, 5, 4, 3, 2, 1, 0].map((bit) => ({ value: bit, label: String(bit), name: `Bit ${bit}` })),
                    ]}
                    onChange={(plane) => onLens({ ...lens, plane: plane < 0 ? null : plane })}
                  />
                </div>
              </div>
            </>
          )}
        </div>
      )}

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
        onPointerLeave={() => setPixel(null)}
        onDragOver={(event) => {
          event.preventDefault()
          setOver(target !== null)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => {
          event.preventDefault()
          setOver(false)
          const file = event.dataTransfer.files[0]
          if (file && target && !state.task) void state.upload(target, file)
        }}
        onKeyDown={onKeyDown}
      >
        {single && picture(single, shown === 'original' ? 'Original' : suspectLabel)}
        {single && tag(`${shown === 'original' ? 'Original' : suspectLabel}: ${single.filename}`, 'left')}
        {!single && (shown === 'original' || shown === 'suspect') && (
          <div className="absolute inset-0 grid place-items-center p-6 text-center">
            <div className={`max-w-sm rounded-lg border border-dashed px-8 py-7 ${over ? 'border-ore bg-ore/10' : 'border-line-strong'}`}>
              <ImagePlus aria-hidden className="mx-auto mb-3 size-7 text-muted" />
              <p className="font-medium">
                {shown === 'original' ? 'Drop a PNG here to hide data in it' : 'Drop a PNG here to examine it'}
              </p>
              <p className="mt-1 text-muted">
                {shown === 'original'
                  ? 'Or choose the original image in the controls. The file is never changed.'
                  : 'Or choose a stego or suspected image in the controls.'}
              </p>
            </div>
          </div>
        )}
        {shown === 'difference' &&
          original &&
          suspect &&
          picture(suspect, 'Difference between the original and stego images', api.differenceUrl(original.id, suspect.id, mode))}
        {shown === 'side' && original && suspect && (
          <div className="absolute inset-0 grid grid-cols-2">
            <div className="relative overflow-hidden border-r border-line-strong">
              {picture(original, 'Original')}
              {tag('Original', 'left')}
            </div>
            <div className="relative overflow-hidden">
              {picture(suspect, suspectLabel)}
              {tag(suspectLabel, 'right')}
            </div>
          </div>
        )}
        {shown === 'slider' && original && suspect && (
          <>
            {picture(suspect, suspectLabel)}
            <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }}>
              <div className="absolute inset-0 bg-ground" />
              {picture(original, 'Original')}
            </div>
            <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-ore" style={{ left: `${split}%` }} />
            {tag('Original', 'left')}
            {tag(suspectLabel, 'right')}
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
      {reference && (
        <div className="space-y-1 border-t border-line bg-panel px-3 py-1.5 text-xs">
          {caption && <p aria-live="polite">{caption}</p>}
          <PixelReadout
            position={pixel}
            images={shown === 'original' ? [['Original', original]] : shown === 'suspect' ? [[suspectLabel, suspect]] : [['Original', original], [suspectLabel, suspect]]}
          />
        </div>
      )}
    </section>
  )
}

/** Keeps the last picture dimmed until the next view arrives, so a caption never describes the wrong one. */
function Picture({ src, alt, style }: { src: string; alt: string; style: CSSProperties }) {
  const [done, setDone] = useState<{ src: string; failed: boolean } | null>(null)
  const ready = done?.src === src
  return (
    <>
      <img
        src={src}
        alt={alt}
        draggable={false}
        aria-busy={!ready}
        onLoad={() => setDone({ src, failed: false })}
        onError={() => setDone({ src, failed: true })}
        className={`checkerboard absolute top-0 left-0 max-w-none origin-top-left select-none ${ready ? '' : 'opacity-40'}`}
        style={style}
      />
      {!ready && (
        <p className="absolute bottom-3 left-3 flex items-center gap-2 rounded bg-ground/85 px-2 py-1 text-xs">
          <LoaderCircle aria-hidden className="size-3.5 animate-spin" />
          Drawing the view
        </p>
      )}
      {ready && done.failed && (
        <p role="alert" className="absolute inset-0 grid place-items-center bg-ground p-6 text-center text-bad">
          This view could not be loaded. The image may have left the session. Open it again.
        </p>
      )}
    </>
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
