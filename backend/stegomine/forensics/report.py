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
from ..analysis.findings import NOTICE
from ..core import views
from ..core.image import LoadedImage
from ..stego.engine import EmbedSettings
from .compare import Comparison

LEVELS = {
    "confirmed": "Confirmed",
    "suspected": "Suspected hidden data",
    "anomaly": "Statistical anomaly",
    "mixed": "Mixed signals",
    "ordinary": "Nothing unusual",
    "no_result": "No result",
}
CHANGES_CAPTION = "Changed pixels. In a reduced picture, a mark means any change in its area"
CHANNEL_NAMES = {"R": "Red", "G": "Green", "B": "Blue"}
CHANNEL_STYLES = {"R": ("#b3372e", ""), "G": ("#23713f", "7 4"), "B": ("#2b5cc4", "2 4")}
METHODS = [
    "Shannon entropy of pixel values and of packed bit planes.",
    "Chi-square test on pairs of values (Westfeld and Pfitzmann, 1999), over growing parts of "
    "the image from the top left.",
    "Sample pair analysis on neighboring pixels (Dumitrescu, Wu and Wang, 2003).",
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
        "tool_version": __version__,
        "created_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "notice": NOTICE,
        "image": _properties(filename, image),
        "summary": asdict(analysis.summary),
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
        "metadata": asdict(analysis.metadata),
        "comparison": None,
        "methods": METHODS,
    }
    pictures = [
        ("Examined image", image.rgb),
        ("Lowest bit of each channel", views.layer(image.rgb, "RGB", 0)),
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


def _table(headings: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{escape(text)}</th>" for text in headings)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>" for row in rows
    )
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    return f'<div class="scroll">{table}</div>'


def _facts(rows: list[tuple[str, Any]]) -> str:
    items = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k, v in rows)
    return f"<dl>{items}</dl>"


def _percent(value: float | None, digits: int = 1) -> str:
    return "No result" if value is None else f"{value * 100:.{digits}f}%"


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


STYLE = """
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0 auto;padding:40px 24px;max-width:900px;color:#1a1d1f;background:#fff;
font:14px/1.5 system-ui,sans-serif}
h1{font-size:26px;margin:0}h2{font-size:18px;margin:36px 0 10px}
h3{font-size:14px;margin:20px 0 6px}.finding h3{margin:0}
.sub,figcaption,dt{color:#555c62}.notice{border:1px solid #b98425;background:#fdf6e8;
padding:12px 16px;border-radius:4px;margin:20px 0}
dl{display:grid;grid-template-columns:200px minmax(0,1fr);gap:4px 16px;margin:0}
dd{margin:0;overflow-wrap:anywhere}
.finding{border-top:1px solid #dcdfe1;padding:12px 0;break-inside:avoid}.finding p{margin:4px 0}
.level{float:right;border:1px solid #8a8f94;border-radius:4px;padding:1px 8px;margin-left:12px}
.confirmed,.suspected,.anomaly{background:#8a5a00;border-color:#8a5a00;color:#fff}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:5px 12px 5px 0;border-bottom:1px solid #dcdfe1;vertical-align:top;
overflow-wrap:anywhere}th{font-weight:600}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:20px}
figure{margin:12px 0;break-inside:avoid}figure img,figure svg{width:100%;height:auto;display:block}
figure img{border:1px solid #dcdfe1}svg text{font-size:11px;fill:#555c62}
figure svg.key{display:inline-block;width:28px;height:8px;margin:0 5px 0 10px}
@media(max-width:560px){dl{grid-template-columns:1fr}dd{margin-bottom:6px}}
"""


def to_html(data: ReportData) -> bytes:
    facts = data.facts
    image, metadata, channels = facts["image"], facts["metadata"], facts["channels"]
    sections = [
        f"<h1>Forensic report</h1><p class='sub'>{escape(image['filename'])}. "
        f"Created {escape(facts['created_at'])} by STEGOMINE {escape(facts['tool_version'])}.</p>",
        f"<p class='notice'>{escape(facts['notice'])}</p>",
        "<h2>Findings</h2>",
        f"<p><strong>{escape(facts['summary']['title'])}.</strong> "
        f"{escape(facts['summary']['text'])}</p>",
        *(
            "<div class='finding'>"
            f"<span class='level {item['level']}'>{LEVELS[item['level']]}</span>"
            f"<h3>{escape(item['title'])}</h3><p><strong>{escape(item['measured'])}</strong></p>"
            f"<p>{escape(item['meaning'])}</p><p>Rule: {escape(item['rule'])}</p>"
            f"<p>Innocent explanation: {escape(item['innocent_explanation'])}</p></div>"
            for item in facts["findings"]
        ),
        "<h2>Images</h2><div class='row'>",
        *(_picture(caption, pixels) for caption, pixels in data.pictures),
        "</div><h2>Image properties</h2>",
        _facts(_property_rows(image)),
    ]
    if facts["payloads"]:
        sections += [
            "<h2>STEGOMINE payloads</h2>",
            _table(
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
        _table(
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
        _table(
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
                    _percent(item["planes"][0]["ones"], 2),
                    _percent(item["planes"][0]["transitions"], 2),
                    f"{item['planes'][0]['entropy']:.3f}",
                    _percent(item["sample_pair_estimate"]),
                ]
                for item in channels
            ],
        ),
        _chi_chart(channels),
        "<h2>File contents</h2>",
        _table(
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
            _table(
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
    if metadata["trailing"]:
        extra = metadata["trailing"]
        sections += [
            "<h3>Data after the image</h3>",
            _facts(
                [
                    ("Size", f"{extra['length']:,} bytes"),
                    ("Recognized as", extra["recognized_as"] or "Unknown"),
                    ("First bytes", extra["preview_hex"]),
                ]
            ),
        ]
    methods = "".join(f"<li>{escape(text)}</li>" for text in facts["methods"])
    sections.append(f"<h2>Methods</h2><ul>{methods}</ul>")
    policy = "default-src 'none'; img-src data:; style-src 'unsafe-inline'"
    page = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Forensic report: {escape(image['filename'])}</title><style>{STYLE}</style></head>"
        f"<body>{''.join(sections)}</body></html>"
    )
    return page.encode("utf-8")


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
        _facts(
            [
                ("Original file", data["original"]["filename"]),
                ("Original SHA-256", data["original"]["sha256"]),
                ("Result", "Identical pixels" if data["identical"] else "The pixels differ"),
                ("Changed pixels", f"{data['changed_pixels']:,} ({_percent(share, 2)})"),
                ("Changed area", where),
                ("Largest difference", f"{data['max_difference']} of 255"),
                ("MSE", f"{data['mse']:.6g}"),
                ("PSNR", "Infinite" if data["psnr"] is None else f"{data['psnr']:.2f} dB"),
                ("SSIM", "No result" if data["ssim"] is None else f"{data['ssim']:.6f}"),
            ]
        ),
        "<h3>Quality by channel</h3>",
        _table(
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
        _table(
            ["Channel", *(f"Bit {bit}" for bit in range(8))],
            [
                [CHANNEL_NAMES[name], *(f"{count:,}" for count in counts)]
                for name, counts in data["changed_bits"].items()
            ],
        ),
    ]
