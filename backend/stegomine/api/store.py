"""Images and experiment figures held in memory for the session. Nothing is written to disk."""

from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .. import config
from ..analysis.findings import Finding
from ..analysis.statistics import ChannelStatistics
from ..core.image import LoadedImage
from ..errors import StegomineError
from ..experiments.runner import Trial
from ..forensics.compare import Comparison
from ..stego.engine import EmbedSettings


@dataclass(frozen=True)
class EmbedRecord:
    """How a stored image was produced. It never holds the payload or password."""

    source_id: str
    settings: EmbedSettings
    encrypted: bool
    payload_type: str
    payload_bytes: int
    capacity_bytes: int
    quality: Comparison
    pixels_sha256: str


@dataclass(frozen=True)
class StoredImage:
    id: str
    filename: str
    image: LoadedImage
    embed: EmbedRecord | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    _results: dict[Any, Any] = field(default_factory=dict, repr=False, compare=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def result(self, key: Any, calculate: Callable[[], Any]) -> Any:
        """Calculate once and reuse, so the workspace and reports show the same figures."""
        with self._lock:
            if key not in self._results:
                self._results[key] = calculate()
            return self._results[key]


class ImageStore:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._items: OrderedDict[str, tuple[StoredImage, float]] = OrderedDict()
        self._lock = threading.Lock()
        self._clock = clock

    def add(self, filename: str, image: LoadedImage, embed: EmbedRecord | None = None):
        item = StoredImage(secrets.token_urlsafe(18), filename, image, embed)
        with self._lock:
            self._drop_expired()
            self._items[item.id] = (item, self._clock())
            while len(self._items) > 1 and self._over_limit():
                self._items.popitem(last=False)
        return item

    def get(self, image_id: str) -> StoredImage:
        with self._lock:
            self._drop_expired()
            if image_id not in self._items:
                raise StegomineError(
                    "image_not_found",
                    "That image is no longer in this session. Open it again.",
                    404,
                )
            item, _ = self._items[image_id]
            self._items[image_id] = (item, self._clock())
            self._items.move_to_end(image_id)
            return item

    def remove(self, image_id: str) -> None:
        self.get(image_id)
        with self._lock:
            self._items.pop(image_id, None)

    def list(self) -> list[StoredImage]:
        """Newest first. Listing does not extend an image's lifetime."""
        with self._lock:
            self._drop_expired()
            items = [item for item, _ in self._items.values()]
        return sorted(items, key=lambda item: item.created_at, reverse=True)

    def drop_expired(self) -> None:
        with self._lock:
            self._drop_expired()

    def _over_limit(self) -> bool:
        used = sum(item.image.memory_bytes for item, _ in self._items.values())
        return len(self._items) > config.MAX_STORED_IMAGES or used > config.MAX_STORE_BYTES

    def _drop_expired(self) -> None:
        oldest_allowed = self._clock() - config.IMAGE_TTL_SECONDS
        for image_id, (_, used_at) in list(self._items.items()):
            if used_at < oldest_allowed:
                del self._items[image_id]


@dataclass(frozen=True)
class PayloadRecord:
    """What an experiment stores. The hash makes sure that every trial uses the same content."""

    kind: str
    size: int
    sha256: str
    seed: bytes | None = None


@dataclass(frozen=True)
class Experiment:
    """The figures of one experiment. It never holds pixels or payload content."""

    id: str
    image_id: str
    filename: str
    image_sha256: str
    pixels_sha256: str
    width: int
    height: int
    payload: PayloadRecord
    channels: tuple[ChannelStatistics, ...]
    findings: tuple[Finding, ...]
    trials: list[Trial] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class ExperimentStore:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._items: OrderedDict[str, tuple[Experiment, float]] = OrderedDict()
        self._lock = threading.Lock()
        self._clock = clock

    def add(self, **details: Any) -> Experiment:
        item = Experiment(id=secrets.token_urlsafe(18), **details)
        with self._lock:
            self._drop_expired()
            self._items[item.id] = (item, self._clock())
            while len(self._items) > config.MAX_EXPERIMENTS:
                self._items.popitem(last=False)
        return item

    def get(self, experiment_id: str) -> Experiment:
        with self._lock:
            self._drop_expired()
            if experiment_id not in self._items:
                raise StegomineError(
                    "experiment_not_found",
                    "That experiment is no longer in this session. Run it again.",
                    404,
                )
            item, _ = self._items[experiment_id]
            self._items[experiment_id] = (item, self._clock())
            self._items.move_to_end(experiment_id)
            return item

    def check_room(self, experiment: Experiment) -> None:
        if len(experiment.trials) >= config.MAX_TRIALS:
            raise StegomineError(
                "too_many_trials",
                "This experiment is full. Start a new one.",
                422,
                limit=config.MAX_TRIALS,
            )

    def add_trial(self, experiment: Experiment, trial: Trial) -> int:
        """Return the number of the trial, counted from 1."""
        with self._lock:
            self.check_room(experiment)
            experiment.trials.append(trial)
            return len(experiment.trials)

    def remove(self, experiment_id: str) -> None:
        self.get(experiment_id)
        with self._lock:
            self._items.pop(experiment_id, None)

    def forget_image(self, image_id: str) -> None:
        """Figures describe a private image, so they go when the user removes it."""
        with self._lock:
            for key, (item, _) in list(self._items.items()):
                if item.image_id == image_id:
                    del self._items[key]

    def drop_expired(self) -> None:
        with self._lock:
            self._drop_expired()

    def _drop_expired(self) -> None:
        oldest_allowed = self._clock() - config.IMAGE_TTL_SECONDS
        for key, (_, used_at) in list(self._items.items()):
            if used_at < oldest_allowed:
                del self._items[key]
