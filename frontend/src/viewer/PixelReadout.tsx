import type { ImageInfo } from '../api/client'
import { usePixel, type Position } from './usePixels'

const bits = (value: number) => value.toString(2).padStart(8, '0')

/** Exact color values under the pointer, with their bits. */
export function PixelReadout({ position, images }: { position: Position | null; images: [string, ImageInfo | undefined][] }) {
  return (
    // One fixed row per image, so reading values never resizes the image above.
    <div
      aria-label="Pixel values"
      role="group"
      className={`flex gap-x-4 overflow-hidden whitespace-nowrap text-muted ${images.length > 1 ? 'h-10' : 'h-5'}`}
    >
      {position ? (
        <>
          <span className="min-w-24 tabular-nums">
            x {position.x}, y {position.y}
          </span>
          <div>
            {images.map(([label, image]) => (
              <Values key={label} label={images.length > 1 ? label : null} imageId={image?.id} position={position} />
            ))}
          </div>
        </>
      ) : (
        'Point at the image to read pixel values.'
      )}
    </div>
  )
}

function Values({ label, imageId, position }: { label: string | null; imageId: string | undefined; position: Position }) {
  const values = usePixel(imageId, position)
  return (
    <div className="flex h-5 gap-x-3">
      {label && <span className="w-16">{label}</span>}
      {values && [...'RGBA'].slice(0, values.length).map((name, index) => (
        <span key={name} className="font-mono text-ink">
          <span className="text-muted">{name}</span> {String(values[index]).padStart(3, '\u2007')}{' '}
          <span className="text-muted max-sm:hidden">{bits(values[index]!)}</span>
        </span>
      ))}
    </div>
  )
}
