"""Forensic reports built only from results the engines have already calculated."""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from html import escape
from typing import Any

import cv2
import numpy as np

from .. import __version__
from ..analysis.analyze import Analysis
from ..analysis.colors import COLOR_METHOD
from ..analysis.evidence import vocabulary
from ..analysis.findings import NOTICE, describe_repeat
from ..analysis.layouts import describe_content, describe_layout
from ..analysis.weighted import PLANES, WEIGHTED_METHOD
from ..core import views
from ..core.image import LoadedImage
from ..stego.engine import EmbedSettings
from .compare import Comparison
from .html import (
    CHANNEL_NAMES,
    bullets,
    definitions,
    glossary,
    grouped,
    overview,
    page,
    percent,
    share,
    table,
)

# Files without this field come from version 1.4.0 or older. Later versions only added fields.
FORMAT_VERSION = 2
CHANGES_CAPTION = "Changed pixels. In a reduced picture, a mark means any change in its area"
CHANNEL_STYLES = {"R": ("#b3372e", ""), "G": ("#23713f", "7 4"), "B": ("#2b5cc4", "2 4")}
METHODS = [
    "Shannon entropy of pixel values and of packed bit planes.",
    "Chi-square test on pairs of values (Westfeld and Pfitzmann, 1999), over growing parts of "
    "the image from the top left.",
    "Sample pair analysis on neighboring pixels (Dumitrescu, Wu and Wang, 2003).",
    WEIGHTED_METHOD,
    COLOR_METHOD,
    "Search for readable data in the first 512 bytes of common pixel layouts.",
    "Search for readable text at every later bit of common pixel layouts, by pairs of characters.",
    "Search for equal rows of bits in planes 0 to 4, where the higher bits of the pixels differ.",
    "MSE and PSNR over all RGB values. SSIM with an 11 by 11 Gaussian window "
    "(Wang and others, 2004).",
]


def _properties(filename: str, image: LoadedImage) -> dict[str, Any]:
    # Hashing again confirms that the bytes held in memory are still the uploaded bytes.
    digest = hashlib.sha256(image.data).hexdigest()
    return {
        "filename": filename,
        "sha256": digest,
        "unchanged_since_upload": digest == image.sha256,
        "file_bytes": len(image.data),
        "width": image.width,
        "height": image.height,
        "color_mode": image.color_mode,
        "bit_depth": image.structure.bit_depth,
        "interlaced": image.structure.interlaced,
        "has_alpha": image.alpha is not None,
        "analyzed_as": "RGB, 8 bits per channel",
    }


class ReportData:
    """The figures in `facts` are the whole JSON report. The images are for HTML only."""

    def __init__(self, facts: dict[str, Any], pictures: list[tuple[str, np.ndarray]]) -> None:
        self.facts = facts
        self.pictures = pictures


def collect(
    filename: str,
    image: LoadedImage,
    analysis: Analysis,
    *,
    original: tuple[str, LoadedImage] | None = None,
    comparison: Comparison | None = None,
    now: datetime | None = None,
) -> ReportData:
    facts: dict[str, Any] = {
        "report": "STEGOMINE forensic report",
        "format_version": FORMAT_VERSION,
        "tool_version": __version__,
        "created_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "notice": NOTICE,
        "image": _properties(filename, image),
        "summary": asdict(analysis.summary),
        "overview": asdict(analysis.overview),
        "findings": [asdict(item) for item in analysis.findings],
        "payloads": [
            {
                "type": header.payload_type.name.lower(),
                "encrypted": header.encrypted,
                "stored_bytes": header.body_length,
                "channels": (settings := EmbedSettings.from_header(header)).channels,
                "bits": settings.bits,
                "planes": list(settings.planes),
                "format_version": header.version,
                "placement": "scattered" if settings.scattered else "sequential",
            }
            for header in analysis.detection.headers
        ],
        "channels": [asdict(item) for item in analysis.channels],
        "colors": asdict(analysis.colors),
        "metadata": asdict(analysis.metadata),
        "layouts": [
            {
                "description": describe_layout(item.layout),
                "result": describe_content(item.content),
                **asdict(item),
            }
            for item in analysis.layouts
        ],
        "texts": [
            {
                "description": describe_layout(item.layout),
                "result": describe_content(item.content),
                **asdict(item),
            }
            for item in analysis.texts
        ],
        "repeats": [
            {
                "description": describe_layout(item.layout),
                "result": describe_repeat(item),
                "holds": describe_content(item.content),
                **asdict(item),
            }
            for item in analysis.repeats
        ],
        "transparency": asdict(analysis.transparency) if analysis.transparency else None,
        "pixel_note": analysis.pixel_note,
        "comparison": None,
        "methods": METHODS,
        "vocabulary": {
            name: {key: asdict(term) for key, term in terms.items()}
            for name, terms in vocabulary().items()
        },
    }
    pictures = [
        ("Examined image", image.rgb),
        ("Lowest bit of each channel", views.layer(image.rgb, "RGB", 0)),
    ]
    if image.alpha is not None:
        pictures += [
            ("Transparency channel, from 0 (black) to 255 (white)", image.alpha),
            ("Lowest bit of the transparency channel", views.layer(image.rgb, "A", 0, image.alpha)),
        ]
    if original and comparison:
        name, first = original
        facts["comparison"] = {"original": _properties(name, first), **asdict(comparison)}
        pictures.append((CHANGES_CAPTION, _mark_changes(first.rgb, image.rgb)))
    return ReportData(facts, pictures)


def _mark_changes(first: np.ndarray, second: np.ndarray, limit: int = 520) -> np.ndarray:
    """Shrink the change map without losing isolated pixels, which averaging would hide."""
    marked = views.changed_pixels(first, second)
    step = max(1, -(-max(first.shape[:2]) // limit))
    if step == 1:
        return marked
    small = marked[::step, ::step].copy()
    changed = (first != second).any(axis=2)
    rows, columns = np.nonzero(changed)
    small[rows // step, columns // step] = views.HIGHLIGHT
    return small


def to_json(data: ReportData) -> bytes:
    return json.dumps(data.facts, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def _picture(caption: str, pixels: np.ndarray) -> str:
    scale = 520 / max(pixels.shape[:2])
    if scale < 1:
        size = (max(1, round(pixels.shape[1] * scale)), max(1, round(pixels.shape[0] * scale)))
        pixels = cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)
    encoded = base64.b64encode(views.to_png(np.ascontiguousarray(pixels))).decode("ascii")
    label = escape(caption)
    return (
        f'<figure><img alt="{label}" src="data:image/png;base64,{encoded}">'
        f"<figcaption>{label}</figcaption></figure>"
    )


def _histogram(channel: dict[str, Any]) -> str:
    counts, top = channel["histogram"], max(channel["histogram"])
    points = " ".join(f"{i},{100 - 96 * count / top:.1f}" for i, count in enumerate(counts))
    name = CHANNEL_NAMES[channel["channel"]]
    color = CHANNEL_STYLES[channel["channel"]][0]
    return (
        f'<figure><svg viewBox="0 0 256 114" role="img" aria-label="{name} histogram">'
        f'<polygon points="0,100 {points} 255,100" fill="{color}"/>'
        '<line x1="0" x2="256" y1="100" y2="100" stroke="#8a8f94"/>'
        '<text x="0" y="111">0</text><text x="256" y="111" text-anchor="end">255</text></svg>'
        f"<figcaption>{name}, tallest bar {top:,} pixels</figcaption></figure>"
    )


def _chi_chart(channels: list[dict[str, Any]]) -> str:
    lines, legend = [], []
    for channel in channels:
        color, dash = CHANNEL_STYLES[channel["channel"]]
        name = CHANNEL_NAMES[channel["channel"]]
        points = " ".join(
            f"{40 + point['portion'] * 560:.1f},{170 - point['p_value'] * 150:.1f}"
            for point in channel["chi_square"]
            if point["p_value"] is not None
        )
        style = f'fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{dash}"'
        lines.append(f'<polyline points="{points}" {style}/>')
        key = f'<svg class="key" viewBox="0 0 28 8"><path d="M0 4H28" {style}/></svg>'
        legend.append(f"<span>{key}{name}</span>")
    return (
        '<figure class="wide"><svg viewBox="0 0 620 200" role="img" '
        'aria-label="Chi-square p-value by portion of the image">'
        '<path d="M40 20H600M40 95H600" stroke="#dcdfe1"/><path d="M40 170H600" stroke="#8a8f94"/>'
        '<text x="34" y="24" text-anchor="end">1</text><text x="34" y="99" text-anchor="end">0.5'
        '</text><text x="34" y="174" text-anchor="end">0</text><text x="40" y="190">0%</text>'
        '<text x="600" y="190" text-anchor="end">100% of the image</text>'
        f"{''.join(lines)}</svg><figcaption>Chi-square p-value over a growing part of the image, "
        f"from the top left. {' '.join(legend)}</figcaption></figure>"
    )


def _row_chart(channels: list[dict[str, Any]], place: dict[str, Any]) -> str:
    """The estimate from the top of the image to the bottom, for the plane of a finding."""
    lines, legend = [], []
    for channel in channels:
        color, dash = CHANNEL_STYLES[channel["channel"]]
        bands = channel["weighted"]["planes"][place["plane"]]["bands"]
        points = " ".join(
            f"{40 + (index + 0.5) / len(bands) * 560:.1f},{170 - min(1, max(0, value)) * 150:.1f}"
            for index, value in enumerate(bands)
            if value is not None
        )
        style = f'fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{dash}"'
        lines.append(f'<polyline points="{points}" {style}/>')
        key = f'<svg class="key" viewBox="0 0 28 8"><path d="M0 4H28" {style}/></svg>'
        legend.append(f"<span>{key}{CHANNEL_NAMES[channel['channel']]}</span>")
    left, right = (40 + place[side] * 560 for side in ("start", "end"))
    rows = f"{percent(place['start'])} to {percent(place['end'])} of the image height"
    return (
        '<figure class="wide"><svg viewBox="0 0 620 200" role="img" '
        f'aria-label="Estimated share of replaced bits in plane {place["plane"]} by row">'
        f'<rect x="{left:.1f}" y="20" width="{right - left:.1f}" height="150" fill="#fdf1da"/>'
        '<path d="M40 20H600M40 95H600" stroke="#dcdfe1"/><path d="M40 170H600" stroke="#8a8f94"/>'
        '<text x="34" y="24" text-anchor="end">100%</text><text x="34" y="99" text-anchor="end">'
        '50%</text><text x="34" y="174" text-anchor="end">0%</text><text x="40" y="190">Top</text>'
        '<text x="600" y="190" text-anchor="end">Bottom</text>'
        f"{''.join(lines)}</svg><figcaption>Estimated share of replaced bits in plane "
        f"{place['plane']}, from the top of the image to the bottom. Marked: {rows}. "
        f"{' '.join(legend)}</figcaption></figure>"
    )


def _plane_table(channels: list[dict[str, Any]]) -> str:
    return table(
        ["Bit plane", *(CHANNEL_NAMES[item["channel"]] for item in channels)],
        [
            [
                f"{plane} (lowest)" if plane == 0 else plane,
                *(share(item["weighted"]["planes"][plane]["estimate"]) for item in channels),
            ]
            for plane in reversed(range(PLANES))
        ],
    )


def to_html(data: ReportData) -> bytes:
    facts = data.facts
    image, metadata, channels = facts["image"], facts["metadata"], facts["channels"]
    sections = [
        f"<h1>Forensic report</h1><p class='sub'>{escape(image['filename'])}. "
        f"Created {escape(facts['created_at'])} by STEGOMINE {escape(facts['tool_version'])}.</p>",
        f"<p class='notice'>{escape(facts['notice'])}</p>",
        "<h2>Result</h2>",
        f"<p><strong>{escape(facts['summary']['title'])}.</strong> "
        f"{escape(facts['summary']['text'])}</p>",
        "<h2>Lines of evidence</h2>",
        overview(facts["overview"]),
        "<h2>All findings</h2>",
        grouped(facts["findings"]),
        "<h2>How to read these results</h2>",
        glossary(),
        "<h2>Images</h2><div class='row'>",
        *(_picture(caption, pixels) for caption, pixels in data.pictures),
        "</div><h2>Image properties</h2>",
        definitions(_property_rows(image)),
    ]
    if facts["payloads"]:
        sections += [
            "<h2>STEGOMINE payloads</h2>",
            table(
                ["Type", "Encrypted", "Stored bytes", "Channels", "Bit planes", "Placement"],
                [
                    [
                        item["type"],
                        "Yes" if item["encrypted"] else "No",
                        f"{item['stored_bytes']:,}",
                        item["channels"],
                        ", ".join(str(plane) for plane in item["planes"]),
                        item["placement"],
                    ]
                    for item in facts["payloads"]
                ],
            ),
        ]
    if facts["comparison"]:
        sections += _comparison_section(facts["comparison"])
    sections += [
        "<h2>Color channels</h2><div class='row'>",
        *(_histogram(channel) for channel in channels),
        "</div>",
        table(
            ["Channel", "Mean", "Deviation", "Range", "Distinct values", "Entropy (max 8)"],
            [
                [
                    CHANNEL_NAMES[item["channel"]],
                    f"{item['mean']:.2f}",
                    f"{item['deviation']:.2f}",
                    f"{item['minimum']} to {item['maximum']}",
                    item["distinct_values"],
                    f"{item['entropy']:.3f}",
                ]
                for item in channels
            ],
        ),
        "<h2>Lowest bits</h2>",
        table(
            [
                "Channel",
                "Bits set to 1",
                "Neighbors that differ",
                "Entropy (max 8)",
                "Pair estimate",
            ],
            [
                [
                    CHANNEL_NAMES[item["channel"]],
                    percent(item["planes"][0]["ones"], 2),
                    percent(item["planes"][0]["transitions"], 2),
                    f"{item['planes'][0]['entropy']:.3f}",
                    percent(None if facts["pixel_note"] else item["sample_pair_estimate"]),
                ]
                for item in channels
            ],
        ),
        *_pixel_tests(facts),
        *_transparency_section(facts["transparency"]),
        "<h2>File contents</h2>",
        table(
            ["Section", "Purpose", "Count", "Bytes"],
            [
                [
                    item["kind"],
                    item["description"] or "Not in the PNG standard",
                    item["count"],
                    f"{item['total_bytes']:,}",
                ]
                for item in metadata["chunks"]
            ],
        ),
    ]
    if metadata["entries"]:
        sections += [
            "<h3>Metadata</h3>",
            table(
                ["Section", "Name", "Value"],
                [
                    [
                        item["source"],
                        item["name"],
                        item["value"] + (" (shortened)" if item["truncated"] else ""),
                    ]
                    for item in metadata["entries"]
                ],
            ),
        ]
    if metadata["entries_omitted"]:
        sections.append(f"<p>{metadata['entries_omitted']} more entries are not listed.</p>")
    sections += _extra_bytes(metadata)
    if facts["layouts"]:
        sections += [
            "<h3>Readable data in the pixels</h3>",
            table(
                ["Layout", "Skipped bytes", "Result", "Start"],
                [
                    [item["description"], item["offset"], item["result"], item["preview"]]
                    for item in facts["layouts"]
                ],
            ),
        ]
    if facts["texts"]:
        sections += [
            "<h3>Readable text at other positions</h3>",
            table(
                ["Layout", "Column", "Row", "Skipped bytes", "Result", "Start"],
                [
                    [
                        item["description"],
                        item["column"],
                        item["row"],
                        item["offset"],
                        item["result"],
                        item["preview"],
                    ]
                    for item in facts["texts"]
                ],
            ),
        ]
    if facts["repeats"]:
        sections += [
            "<h3>Repeated bits</h3>",
            "<p>The same bits are stored more than once. This does not prove hidden data.</p>",
            table(
                ["Layout", "Copies", "Content of one copy"],
                [[item["description"], item["result"], item["holds"]] for item in facts["repeats"]],
            ),
            table(
                ["Layout", "From column", "Row", "To column", "Row", "Copies"],
                [
                    [
                        item["description"],
                        part["column"],
                        part["row"],
                        part["end_column"],
                        part["end_row"],
                        f"{part['copies']:.1f}",
                    ]
                    for item in facts["repeats"]
                    for part in item["parts"]
                ],
            ),
            *(
                f"<p>{escape(item['description'])}: {item['part_count'] - len(item['parts']):,} "
                "more places are not listed.</p>"
                for item in facts["repeats"]
                if item["part_count"] > len(item["parts"])
            ),
        ]
    sections += ["<h2>Methods</h2>", bullets(facts["methods"])]
    return page(f"Forensic report: {image['filename']}", sections)


def _pixel_tests(facts: dict[str, Any]) -> list[str]:
    """Charts of the pixel tests, or the reason why they do not apply."""
    if facts["pixel_note"]:
        return [f"<h2>Pixel tests</h2><p>{escape(facts['pixel_note'])}</p>"]
    channels = facts["channels"]
    return [
        _chi_chart(channels),
        "<h2>Replaced bits by plane</h2>",
        "<p>Estimated share of replaced bits. The findings say whether this image suits the "
        "method and which values are unusual.</p>",
        _plane_table(channels),
        *(
            _row_chart(channels, place)
            for item in facts["findings"]
            for place in item["places"]
            if place["start"] is not None
        ),
    ]


def _transparency_section(found: dict[str, Any] | None) -> list[str]:
    if not found:
        return []
    return [
        "<h2>Transparency channel</h2>",
        definitions(
            [
                ("Opaque pixels", percent(found["opaque"], 2)),
                ("Partly transparent", percent(found["partial"], 2)),
                ("Fully transparent", percent(found["clear"], 2)),
                ("Colors stored in fully transparent pixels", f"{found['clear_colors']:,}"),
                ("Different values", found["distinct_values"]),
                ("Range", f"{found['minimum']} to {found['maximum']}"),
                ("Entropy (max 8)", f"{found['entropy']:.3f}"),
            ]
        ),
        table(
            ["Bit plane", "Bits set to 1", "Neighbors that differ", "Entropy (max 8)"],
            [
                [
                    item["plane"],
                    percent(item["ones"], 2),
                    percent(item["transitions"], 2),
                    f"{item['entropy']:.3f}",
                ]
                for item in reversed(found["planes"])
            ],
        ),
    ]


def _extra_bytes(metadata: dict[str, Any]) -> list[str]:
    """Everything found outside the picture, each kind under its own name."""
    pixels = metadata["pixel_data"]
    found = [
        ("Behind the compressed pixels", pixels["after_stream"]),
        ("Below the last row", pixels["after_rows"]),
        ("After the end of the image", metadata["trailing"]),
        *((f"{note['kind']}: {note['text']}", note["extra"]) for note in metadata["notes"]),
    ]
    rows = [
        [
            place,
            ("" if extra["complete"] else "More than ") + f"{extra['length']:,}" if extra else "",
            (extra["recognized_as"] or "Unknown") if extra else "",
            extra["preview_hex"] if extra else "",
        ]
        for place, extra in found
        if extra or ":" in place
    ]
    if not rows:
        return []
    return [
        "<h3>Bytes outside the picture</h3>",
        table(["Place", "Bytes", "Recognized as", "First bytes"], rows),
    ]


def _property_rows(image: dict[str, Any]) -> list[tuple[str, Any]]:
    return [
        ("File", image["filename"]),
        ("SHA-256", image["sha256"]),
        ("File integrity", _integrity(image)),
        ("File size", f"{image['file_bytes']:,} bytes"),
        ("Dimensions", f"{image['width']} × {image['height']} pixels"),
        ("Color", f"{image['color_mode']}, {image['bit_depth']}-bit"),
        ("Transparency", "Yes" if image["has_alpha"] else "No"),
        ("Interlaced", "Yes" if image["interlaced"] else "No"),
    ]


def _integrity(image: dict[str, Any]) -> str:
    if image["unchanged_since_upload"]:
        return "PNG checksums valid, unchanged since it was opened"
    return "The stored bytes no longer match the opened file"


def _comparison_section(data: dict[str, Any]) -> list[str]:
    region = data["changed_region"]
    where = (
        f"{region['width']} × {region['height']} pixels from ({region['left']}, {region['top']})"
        if region
        else "None"
    )
    share = data["changed_pixels"] / data["total_pixels"]
    return [
        "<h2>Comparison with the original</h2>",
        definitions(
            [
                ("Original file", data["original"]["filename"]),
                ("Original SHA-256", data["original"]["sha256"]),
                ("Result", "Identical pixels" if data["identical"] else "The pixels differ"),
                ("Changed pixels", f"{data['changed_pixels']:,} ({percent(share, 2)})"),
                ("Changed area", where),
                ("Largest difference", f"{data['max_difference']} of 255"),
                ("MSE", f"{data['mse']:.6g}"),
                ("PSNR", "Infinite" if data["psnr"] is None else f"{data['psnr']:.2f} dB"),
                ("SSIM", "No result" if data["ssim"] is None else f"{data['ssim']:.6f}"),
            ]
        ),
        "<h3>Quality by channel</h3>",
        table(
            ["Channel", "MSE", "PSNR", "SSIM"],
            [
                [
                    CHANNEL_NAMES[name],
                    f"{item['mse']:.6g}",
                    "Infinite" if item["psnr"] is None else f"{item['psnr']:.2f} dB",
                    "No result" if item["ssim"] is None else f"{item['ssim']:.6f}",
                ]
                for name, item in data["channels"].items()
            ],
        ),
        "<h3>Changed pixels by bit</h3>",
        table(
            ["Channel", *(f"Bit {bit}" for bit in range(8))],
            [
                [CHANNEL_NAMES[name], *(f"{count:,}" for count in counts)]
                for name, counts in data["changed_bits"].items()
            ],
        ),
    ]
