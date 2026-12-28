import type { Quality } from '../api/client'
import { Facts } from '../ui/controls'
import { CHANNEL_NAMES, count, percent } from '../ui/format'

export function ComparisonFacts({ comparison }: { comparison: Quality }) {
  if (comparison.identical) return <p>Every pixel has the same color in both images.</p>
  const { changed_region: region } = comparison
  // Show bits up to the highest one that changed in any channel.
  const highest = Math.max(...Object.values(comparison.changed_bits).map((bits) => bits.findLastIndex(Boolean)))
  const shown = Array.from({ length: highest + 1 }, (_, bit) => bit)
  return (
    <>
      <Facts
        rows={[
          ['MSE', comparison.mse.toPrecision(3)],
          ['PSNR', comparison.psnr === null ? 'Infinite' : `${comparison.psnr.toFixed(2)} dB`],
          ['SSIM', comparison.ssim === null ? 'Image too small' : comparison.ssim.toFixed(6)],
          ['Pixels changed', `${count(comparison.changed_pixels)} (${percent(comparison.changed_pixels, comparison.total_pixels)})`],
          ['Largest change', `${comparison.max_difference} of 255`],
          ...(region
            ? [['Changed area', `${count(region.width)} × ${count(region.height)} from (${region.left}, ${region.top})`] as [string, string]]
            : []),
        ]}
      />
      <p className="text-xs text-muted">
        Lower MSE, higher PSNR and SSIM closer to 1 mean a smaller change. Above about 40 dB, changes are rarely visible.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-right tabular-nums">
          <caption className="pb-1 text-left text-muted">Changed pixels by bit</caption>
          <thead className="text-muted">
            <tr>
              <th scope="col" className="text-left font-normal">Bit</th>
              {(['R', 'G', 'B'] as const).map((name) => (
                <th key={name} scope="col" className="pl-2 font-normal">{CHANNEL_NAMES[name]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((bit) => (
              <tr key={bit} className="border-t border-line">
                <th scope="row" className="py-1 text-left font-normal">{bit === 0 ? '0 (lowest)' : bit}</th>
                {(['R', 'G', 'B'] as const).map((name) => (
                  <td key={name} className="pl-2">{count(comparison.changed_bits[name][bit]!)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
