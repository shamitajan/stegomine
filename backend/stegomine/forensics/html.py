"""Building blocks for standalone HTML files. Every value is escaped here."""

from __future__ import annotations

from html import escape
from typing import Any

from ..analysis.evidence import GROUPS, KINDS, LEVELS, LINKS, NOTES, REASONS

CHANNEL_NAMES = {"R": "Red", "G": "Green", "B": "Blue"}


def table(headings: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{escape(text)}</th>" for text in headings)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>" for row in rows
    )
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    return f'<div class="scroll">{table}</div>'


def definitions(rows: list[tuple[str, Any]]) -> str:
    items = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k, v in rows)
    return f"<dl>{items}</dl>"


def percent(value: float | None, digits: int = 1) -> str:
    return "No result" if value is None else f"{value * 100:.{digits}f}%"


def share(value: float | None) -> str:
    """An estimated share. Estimates can fall slightly outside 0 to 100%."""
    return percent(None if value is None else min(1.0, max(0.0, value)))


def bullets(items: list[str]) -> str:
    return f"<ul>{''.join(f'<li>{escape(text)}</li>' for text in items)}</ul>"


def evidence_notes(item: dict[str, Any]) -> list[str]:
    """What belongs beside a result, in the same order and words as in the application."""
    lines = []
    if item["size"]:
        lines.append(f"{NOTES['size'].label}: {escape(item['size']['text'])}")
    if item["supported_by"]:
        lines.append(f"{NOTES['supported_by'].label}: {escape('; '.join(item['supported_by']))}")
    for reason in item["reasons"]:
        where = f" ({reason['where']})" if reason["where"] else ""
        text = f"{reason['source']}{where}. {reason['text']}"
        lines.append(f"{REASONS[reason['kind']].label}: {escape(text)}")
    lines += [f"{LINKS[link['kind']].label}: {escape(link['text'])}" for link in item["related"]]
    for name in ("reference", "false_finds"):
        if item.get(name):
            lines.append(f"{NOTES[name].label}: {escape(item[name]['text'])}")
    return lines


def _values(items: list[dict[str, Any]]) -> str:
    """Measured values beside their limits, one row for each plane."""
    if not items:
        return ""
    rows = []
    for plane in sorted({item["plane"] for item in items}):
        cells = {item["channel"]: item for item in items if item["plane"] == plane}
        rows.append([plane, *(_value(cells.get(name)) for name in CHANNEL_NAMES)])
    heading = (
        f"<p>{NOTES['measurements'].label}. An asterisk marks a channel with all it needs.</p>"
    )
    return heading + table(["Plane", *CHANNEL_NAMES.values()], rows)


def _value(item: dict[str, Any] | None) -> str:
    if item is None:
        return "No result"
    value = min(1.0, max(0.0, item["value"]))
    return f"{percent(value)} of {percent(item['limit'])}{' *' if item['reached'] else ''}"


def overview(data: dict[str, Any]) -> str:
    """The separate lines of evidence, and what stays open."""
    parts = [
        table(
            ["Line of evidence", "Result", "Based on"],
            [[line["title"], LEVELS[line["level"]].label, line["text"]] for line in data["lines"]],
        )
    ]
    for heading, name in OVERVIEW_PARTS:
        if data[name]:
            parts += [f"<h3>{heading}</h3>", bullets(data[name])]
    return "".join(parts)


OVERVIEW_PARTS = (
    ("What does not fit together", "disagreements"),
    ("Keep in mind", "notes"),
    ("Not examined", "not_examined"),
    ("Known limits of the pixel tests", "limits"),
)


def grouped(items: list[dict[str, Any]]) -> str:
    """All findings under the headings of their groups."""
    parts = []
    for name, term in GROUPS.items():
        members = [item for item in items if item["group"] == name]
        if members:
            parts.append(f"<h3 class='group'>{term.label} ({len(members)})</h3>")
            parts.append(f"<p class='kind'>{term.meaning}</p>")
            parts += map(finding, members)
    return "".join(parts)


def finding(item: dict[str, Any]) -> str:
    """One finding, in the same order and words as in the application."""
    lines = [f"<strong>{escape(item['measured'])}</strong>", *evidence_notes(item)]
    lines += [
        escape(item["meaning"]),
        f"Rule: {escape(item['rule'])}",
        f"Innocent explanation: {escape(item['innocent_explanation'])}",
    ]
    return (
        f"<div class='finding'><span class='level {item['level']}'>"
        f"{LEVELS[item['level']].label}</span><h4>{escape(item['title'])}</h4>"
        f"<p class='kind'>{KINDS[item['kind']].label}</p>"
        + "".join(f"<p>{line}</p>" for line in lines)
        + _values(item["measurements"])
        + "</div>"
    )


def glossary() -> str:
    """What the labels mean."""
    return "".join(
        f"<h3>{heading}</h3>" + definitions([(term.label, term.meaning) for term in terms.values()])
        for heading, terms in (
            ("Groups", GROUPS),
            ("Kinds of evidence", KINDS),
            ("Results", LEVELS),
            ("Reasons", REASONS),
            ("Related findings", LINKS),
        )
    )


STYLE = """
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0 auto;padding:40px 24px;max-width:900px;color:#1a1d1f;background:#fff;
font:14px/1.5 system-ui,sans-serif}
h1{font-size:26px;margin:0}h2{font-size:18px;margin:36px 0 10px}
h3,h4{font-size:14px;margin:20px 0 6px}h3.group{font-size:16px;margin-top:28px}.finding h4{margin:0}
.sub,.kind,figcaption,dt{color:#555c62}.notice{border:1px solid #b98425;background:#fdf6e8;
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


def page(title: str, sections: list[str]) -> bytes:
    """A document that loads nothing and runs no scripts."""
    policy = "default-src 'none'; img-src data:; style-src 'unsafe-inline'"
    text = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head>"
        f"<body>{''.join(sections)}</body></html>"
    )
    return text.encode("utf-8")
