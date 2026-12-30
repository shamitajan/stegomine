"""Count pictures without hidden data in which the layout search still reads something."""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from stegomine.analysis.layouts import describe_content, describe_layout, search
from stegomine.core.image import LoadedImage
from stegomine.core.png import PngStructure

from . import catalog


def as_loaded(path: Path) -> LoadedImage:
    """Full pixels of any image in the benchmark, which holds JPEG files too."""
    with Image.open(path) as image:
        transparent = "A" in image.getbands() or "transparency" in image.info
        pixels = np.asarray(image.convert("RGBA" if transparent else "RGB"))
    height, width = pixels.shape[:2]
    structure = PngStructure(width, height, 8, 6 if transparent else 2, False, (), 0)
    return LoadedImage(
        b"", pixels[:, :, :3], pixels[:, :, 3] if transparent else None, structure, ""
    )


def _search(path: Path) -> list[str]:
    hits = search(as_loaded(path))
    return [f"{describe_layout(hit.layout)}: {describe_content(hit.content)}" for hit in hits]


def measure(folder: Path, chosen: str, workers: int | None = None) -> str:
    _, items = catalog.catalog()
    items = [item for item in items if item.set == chosen]
    paths = [folder / "images" / item.sha256 for item in items]
    tested, wrong, lines = Counter(), Counter(), []
    with ProcessPoolExecutor(workers) as pool:
        for item, hits in zip(items, pool.map(_search, paths, chunksize=8), strict=True):
            tested[item.group] += 1
            wrong[item.group] += bool(hits)
            lines += [f"{item.sha256}: {text}" for text in hits]
    table = ["| Images | Tested | With a false hit |", "| --- | --- | --- |"]
    table += [f"| {group} | {count} | {wrong[group]} |" for group, count in tested.items()]
    table.append(f"| All | {tested.total()} | {wrong.total()} |")
    return "\n".join([*table, *lines])
