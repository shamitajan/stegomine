"""Collect the set `validation-6` by rules that were fixed before any of its files was downloaded.

`validation-6.json` names the packages, the photographs, the numbers of pictures and the seed. It
was written from lists of packages and file names alone. The pictures are chosen here without
anybody looking at them, and only after the rules of the analysis are fixed in a commit.
"""

from __future__ import annotations

import hashlib
import io
import json
import random
import re
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from . import audit, catalog
from .alarms import picture

PLAN = Path(__file__).with_name("validation-6.json")
NAME = "validation-6"
UBUNTU = "https://archive.ubuntu.com/ubuntu/"
PICTURES = re.compile(r"\.(png|jpe?g|bmp|tga)$", re.IGNORECASE)

Candidate = dict[str, Any]


def describe(member: str, content: bytes) -> Candidate | None:
    """What the rules need to know about a file, or None when it is no usable picture."""
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.load()
            if min(image.size) < 8:
                return None
            bits, colors = audit.mark(image)
            small = image.convert("RGB").resize((64, 64), Image.Resampling.NEAREST)
            return {
                "member": member,
                "sha256": hashlib.sha256(content).hexdigest(),
                "format": image.format,
                "mode": image.mode,
                "width": image.width,
                "height": image.height,
                "colors": len(small.getcolors(4096)),
                "bits": bits,
                "paint": colors,
            }
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None


def _picture(item: Candidate) -> bool:
    return item["width"] * item["height"] >= 60_000 and min(item["width"], item["height"]) >= 100


FITS: dict[str, Callable[[Candidate], bool]] = {
    "screenshots": lambda i: _picture(i) and i["format"] == "PNG",
    "artwork": lambda i: _picture(i) and i["colors"] > 250,
    "clip art": lambda i: _picture(i) and i["colors"] <= 600 and i["format"] == "PNG",
    "pixel art": lambda i: i["format"] != "JPEG" and i["width"] * i["height"] >= 4096,
    "icons": lambda i: (
        i["format"] == "PNG"
        and i["width"] * i["height"] >= 256
        and max(i["width"], i["height"]) <= 256
    ),
    "palette": lambda i: (
        i["format"] == "PNG"
        and i["mode"] == "P"
        and i["width"] * i["height"] >= 10_000
        and min(i["width"], i["height"]) >= 64
    ),
}
"""The same rules as for the sets of earlier versions."""


class Chosen:
    """The pictures so far, with the marks of every picture that must not be repeated."""

    def __init__(self, folder: Path, items: list[catalog.Item]) -> None:
        # The sealed set is compared by SHA-256 only. Its files are not opened.
        open_items = [item for item in items if item.set != "test-4"]
        marks = [(item, audit._mark(folder, item.sha256)) for item in open_items]
        marks = [(item, mark) for item, mark in marks if mark is not None]
        self.compared = len(marks)
        self.hashes = {item.sha256 for item in items}
        self.bits = [mark[1] for _, mark in marks]
        self.paints = [mark[2] for _, mark in marks]
        self.small = [item.group == "icons" for item, _ in marks]
        self.repeated = 0

    def add(self, item: Candidate, group: str) -> bool:
        if item["sha256"] in self.hashes:
            return False
        small = group in ("icons", "pixel art")
        if self.bits and len(
            audit.alike(
                item["bits"],
                item["paint"],
                np.stack(self.bits),
                np.stack(self.paints),
                np.array(self.small) | small,
            )
        ):
            self.repeated += 1
            return False
        self.hashes.add(item["sha256"])
        self.bits.append(item["bits"])
        self.paints.append(item["paint"])
        self.small.append(small)
        return True


def choose(
    candidates: list[Candidate], group: str, pattern: str, count: int, seed: str, chosen: Chosen
) -> list[Candidate]:
    """Up to `count` fitting pictures of one package, in an order that only the seed decides."""
    fitting = [i for i in candidates if re.search(pattern, i["member"]) and FITS[group](i)]
    fitting = sorted({i["sha256"]: i for i in fitting}.values(), key=lambda i: i["sha256"])
    random.Random(f"{seed} {group}").shuffle(fitting)  # noqa: S311
    taken = []
    for item in fitting:
        if len(taken) == count:
            break
        if chosen.add(item, group):
            taken.append(item)
    return taken


def _get(url: str) -> bytes:
    content = b""

    def read() -> None:
        nonlocal content
        with catalog._open(url) as reply:
            content = reply.read(catalog.MAX_FILE_BYTES + 1)

    catalog._patiently(read)
    return content


def _photograph(url: str, member: str, images: Path) -> Candidate | None:
    content = _get(url + urllib.request.quote(member))
    found = describe(member, picture(content, member))
    if found is None:
        return None
    found["sha256"] = hashlib.sha256(content).hexdigest()
    catalog._save(member, content, found["sha256"], images)
    return found


def _random_member(url: str, part: str, start: str) -> str | None:
    """The first listed picture after a random place."""
    query = f"?list-type=2&prefix={part}/&max-keys=1&start-after={part}/{start}"
    found = re.search(rf"<Key>({part}/[0-9a-f]+\.jpg)</Key>", _get(url + query).decode())
    return found[1] if found else None


def _photographs(plan: dict[str, Any], images: Path, chosen: Chosen) -> list[tuple]:
    rows = []
    for group, rule in plan["photographs"].items():
        chance = random.Random(f"{plan['seed']} {group}")  # noqa: S311
        if "part" in rule:
            starts = [f"{chance.getrandbits(64):016x}" for _ in range(rule["count"] * 3 // 2)]
            with ThreadPoolExecutor(12) as pool:
                names = list(pool.map(partial(_random_member, rule["url"], rule["part"]), starts))
            names = list(dict.fromkeys(name for name in names if name))
        else:
            names = [rule["member"].format(name) for name in plan["bursts"]]
            chance.shuffle(names)
        with ThreadPoolExecutor(6) as pool:
            found = pool.map(lambda name, r=rule: _photograph(r["url"], name, images), names)
            taken = 0
            for item in found:
                # One burst may give a photograph to both groups, from two different files.
                known = group == "lossless" and item and item["sha256"] not in chosen.hashes
                if item and taken < rule["count"] and _picture(item):
                    if known or chosen.add(item, group):
                        taken += 1
                        rows.append((group, rule["url"], item))
        print(f"{group}: {taken} of {rule['count']}", flush=True)
    return rows


def _package(
    name: str, place: dict[str, Any], plan: dict[str, Any], folder: Path
) -> list[Candidate]:
    """Every picture of the package that one of its groups could use."""
    path = folder / "archives" / place["file"].rsplit("/", 1)[1]
    if not path.exists():
        source = catalog.Source(UBUNTU + place["file"], place["sha256"], place["bytes"])
        catalog._patiently(partial(catalog._download, source.url, source, path))
    patterns = [
        pattern
        for group in plan["groups"].values()
        for package, pattern in group["packages"]
        if package == name
    ]
    found = []
    for member, content in catalog._members(path):
        if PICTURES.search(member) and any(re.search(pattern, member) for pattern in patterns):
            item = describe(member, content)
            if item is not None and any(fits(item) for fits in FITS.values()):
                (folder / "candidates" / item["sha256"]).write_bytes(content)
                found.append(item)
    path.unlink()
    print(f"{name}: {len(found)} pictures", flush=True)
    return found


def collect(folder: Path, workers: int = 3) -> None:
    """Download, choose and list the set. The list is written once, and never again."""
    plan = json.loads(PLAN.read_text("utf-8"))
    sources, items = catalog.catalog()
    if any(item.set == NAME for item in items):
        raise SystemExit(f"{NAME} is already listed")
    images = folder / "images"
    for name in ("archives", "candidates"):
        (folder / name).mkdir(exist_ok=True)
    chosen = Chosen(folder, items)
    print(f"compared with {chosen.compared:,} pictures of older sets", flush=True)
    rows = _photographs(plan, images, chosen)
    with ThreadPoolExecutor(workers) as pool:
        packages = dict(
            zip(
                plan["packages"],
                pool.map(
                    lambda entry: _package(*entry, plan, folder), list(plan["packages"].items())
                ),
                strict=True,
            )
        )
    for group, rule in plan["groups"].items():
        for package, pattern in rule["packages"]:
            seed = f"{plan['seed']} {package}"
            for item in choose(packages[package], group, pattern, rule["each"], seed, chosen):
                content = (folder / "candidates" / item["sha256"]).read_bytes()
                catalog._save(item["member"], content, item["sha256"], images)
                rows.append((group, UBUNTU + plan["packages"][package]["file"], item))
    print(f"{chosen.repeated} pictures left out because they look like another one")
    data = json.loads(catalog.LIST.read_text("utf-8"))
    places = {source["url"]: index for index, source in enumerate(data["sources"])}
    listed = {UBUNTU + place["file"]: place for place in plan["packages"].values()}
    for group, url, item in rows:
        if url not in places:
            places[url] = len(data["sources"])
            entry = {"url": url}
            if url in listed:
                entry |= {"sha256": listed[url]["sha256"], "bytes": listed[url]["bytes"]}
            data["sources"].append(entry)
        data["images"].append([NAME, group, places[url], item["member"], item["sha256"]])
    written, pictures = (
        ",\n  ".join(json.dumps(entry) for entry in data[name]) for name in ("sources", "images")
    )
    text = f'{{\n "sources": [\n  {written}\n ],\n "images": [\n  {pictures}\n ]\n}}\n'
    catalog.LIST.write_text(text, "utf-8")
