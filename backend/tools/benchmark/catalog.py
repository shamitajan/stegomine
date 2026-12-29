"""The benchmark images: where they come from, and which set each one belongs to.

`images.json` lists every file with its SHA-256. Only listed files are read from an archive, only
into memory, and they are saved under their SHA-256, so no path in an archive is ever used.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import tarfile
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

LIST = Path(__file__).with_name("images.json")
SETS = ("tuning", "validation", "test")
MAX_FILE_BYTES = 100_000_000
# Ubuntu removes replaced packages from its archive. Launchpad keeps them.
LAUNCHPAD = "https://launchpad.net/ubuntu/+archive/primary/+files/"


@dataclass(frozen=True)
class Source:
    url: str
    sha256: str
    size: int


@dataclass(frozen=True)
class Item:
    set: str
    group: str
    """small: small photographs. large: large photographs. artwork: drawings and renderings."""
    source: int
    member: str
    sha256: str


def catalog() -> tuple[list[Source], list[Item]]:
    data = json.loads(LIST.read_text("utf-8"))
    sources = [Source(item["url"], item["sha256"], item["bytes"]) for item in data["sources"]]
    return sources, [Item(*row) for row in data["images"]]


def _download(url: str, source: Source, target: Path) -> None:
    if not url.startswith("https://"):
        raise ValueError("only HTTPS addresses are allowed")
    partial = target.with_suffix(".part")
    digest, size = hashlib.sha256(), 0
    with urllib.request.urlopen(url, timeout=60) as reply, partial.open("wb") as file:  # noqa: S310
        while block := reply.read(1 << 20):
            size += len(block)
            if size > source.size:
                raise ValueError("the download is larger than listed")
            digest.update(block)
            file.write(block)
    if digest.hexdigest() != source.sha256:
        partial.unlink()
        raise ValueError("the download does not match its SHA-256")
    partial.replace(target)


def _package_data(path: Path) -> io.BytesIO:
    """The compressed tar file inside a Debian package, which is an `ar` archive."""
    with path.open("rb") as file:
        if file.read(8) != b"!<arch>\n":
            raise ValueError("not a Debian package")
        while header := file.read(60):
            name, size = header[:16].strip(), int(header[48:58])
            if name.startswith(b"data.tar"):
                content = file.read(size)
                break
            file.seek(size + size % 2, io.SEEK_CUR)
        else:
            raise ValueError("the package holds no data")
    if name.rstrip(b"/").endswith(b".zst"):
        try:
            from compression import zstd  # Python 3.14 or later
        except ImportError:
            tool = shutil.which("dpkg-deb")
            if tool is None:
                raise RuntimeError("Python 3.14 or dpkg-deb is needed to open packages") from None
            command = [tool, "--fsys-tarfile", str(path)]
            content = subprocess.run(command, check=True, capture_output=True).stdout  # noqa: S603
        else:
            content = zstd.decompress(content)
    return io.BytesIO(content)


def _members(path: Path) -> Iterator[tuple[str, bytes]]:
    if path.suffix == ".deb":
        archive = tarfile.open(fileobj=_package_data(path), mode="r:*")
    else:
        archive = tarfile.open(path, mode="r:*")
    with archive:
        for member in archive:
            if member.isfile() and member.size <= MAX_FILE_BYTES:
                yield member.name.removeprefix("./"), archive.extractfile(member).read()


def fetch(folder: Path) -> None:
    """Download what is missing. Safe to run again after an interruption."""
    sources, items = catalog()
    images, archives = folder / "images", folder / "archives"
    images.mkdir(parents=True, exist_ok=True)
    archives.mkdir(exist_ok=True)
    for index, source in enumerate(sources):
        wanted = {
            item.member: item.sha256
            for item in items
            if item.source == index and not (images / item.sha256).exists()
        }
        if not wanted:
            continue
        name = source.url.rsplit("/", 1)[1]
        print(f"{index + 1} of {len(sources)}: {name}", flush=True)
        path = archives / name
        if not path.exists():
            try:
                _download(source.url, source, path)
            except OSError:
                _download(LAUNCHPAD + name, source, path)
        for member, content in _members(path):
            expected = wanted.pop(member, None)
            if expected is None:
                continue
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError(f"{member} does not match its SHA-256")
            partial = images / f"{expected}.part"
            partial.write_bytes(content)
            partial.replace(images / expected)
        if wanted:
            raise ValueError(f"{len(wanted)} listed images are missing from {name}")
        path.unlink()
    print(f"{len(items):,} images are ready")


def read(folder: Path, item: Item) -> bytes:
    content = (folder / "images" / item.sha256).read_bytes()
    if hashlib.sha256(content).hexdigest() != item.sha256:
        raise ValueError(f"{item.sha256} was changed after the download")
    return content
