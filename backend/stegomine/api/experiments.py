"""Routes for the Algorithm Playground. Each trial is one request, so progress is real."""

from __future__ import annotations

import hashlib
import secrets
from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile

from .. import config
from ..analysis.findings import statistical_findings
from ..core.image import pixel_hash
from ..errors import StegomineError
from ..experiments import export, recipe, runner
from ..stego.container import SEED_BYTES, Payload, PayloadType
from . import schemas
from .routes import (
    Experiments,
    Seed,
    Store,
    TestDataSize,
    analysis_of,
    attachment,
    embed_settings,
    heavy,
    read_payload,
)
from .store import PayloadRecord

router = APIRouter(prefix="/api/v1/experiments")

# A real name would take up capacity, change the result and end up in exports.
FILENAME = "payload.bin"


def _read(kind: str, file: UploadFile | None, size: int | None, seed: str | None) -> Payload:
    payload = read_payload(kind, None, file, size, seed)
    if kind == "file":
        return Payload(PayloadType.FILE, payload.content, FILENAME)
    return payload


@router.post("", status_code=201)
def start(
    store: Store,
    experiments: Experiments,
    image_id: Annotated[str, Form(max_length=64)],
    payload_type: Annotated[schemas.PayloadSource, Form()],
    file: Annotated[UploadFile | None, File()] = None,
    payload_bytes: TestDataSize = None,
    payload_seed: Seed = None,
) -> schemas.ExperimentOut:
    source = store.get(image_id)
    payload = _read(payload_type, file, payload_bytes, payload_seed)
    analysis = analysis_of(source)
    experiment = experiments.add(
        image_id=source.id,
        filename=source.filename,
        image_sha256=source.image.sha256,
        pixels_sha256=pixel_hash(source.image.rgb),
        width=source.image.width,
        height=source.image.height,
        payload=PayloadRecord(
            kind=payload_type,
            size=len(payload.content),
            sha256=hashlib.sha256(payload.content).hexdigest(),
            seed=bytes.fromhex(payload_seed) if payload_seed else None,
        ),
        channels=analysis.channels,
        findings=statistical_findings(
            analysis.channels,
            analysis.colors,
            source.image.rgb,
            palette=source.image.has_palette,
        ),
    )
    return schemas.ExperimentOut.of(experiment)


@router.post("/{experiment_id}/trials", status_code=201)
def run_trial(
    store: Store,
    experiments: Experiments,
    experiment_id: str,
    channels: Annotated[str, Form()] = "RGB",
    bits: Annotated[int | None, Form()] = None,
    planes: Annotated[list[int] | None, Form()] = None,
    placement: Annotated[schemas.Placement, Form()] = "sequential",
    seed: Seed = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> schemas.TrialOut:
    experiment = experiments.get(experiment_id)
    experiments.check_room(experiment)
    source = store.get(experiment.image_id)
    scattered = placement == "scattered"
    settings = embed_settings(channels, bits, planes, scattered=scattered)
    chosen = bytes.fromhex(seed) if seed else None
    if scattered and chosen is None:
        chosen = secrets.token_bytes(SEED_BYTES)

    record = experiment.payload
    generated = record.kind == "test_data"
    payload = _read(
        record.kind,
        file,
        record.size if generated else None,
        record.seed.hex() if generated else None,
    )
    # The content is sent again for each trial, so that it is never kept between requests.
    if hashlib.sha256(payload.content).hexdigest() != record.sha256:
        raise StegomineError(
            "payload_changed", "The payload is not the one this experiment started with.", 422
        )
    with heavy:
        trial = runner.run(source.image.rgb, payload, settings, chosen)
    number = experiments.add_trial(experiment, trial)
    return schemas.TrialOut.of(number, trial, experiment.findings)


@router.post("/recipe")
def read_recipe(
    experiments: Experiments,
    file: Annotated[UploadFile, File()],
    experiment_id: Annotated[str | None, Form(max_length=64)] = None,
) -> schemas.RecipeOut:
    """Check an exported file, and compare it with an experiment when one is given."""
    saved = recipe.parse(file.file.read(config.MAX_RECIPE_BYTES + 1))
    differences = changes = None
    if experiment_id is not None:
        repeated = export.collect(experiments.get(experiment_id), fingerprints=True)
        differences = recipe.differences(saved, repeated)
        changes = recipe.rule_changes(saved, repeated)
    return schemas.RecipeOut(
        created_at=saved.created_at,
        tool_version=saved.tool_version,
        format_version=saved.format_version,
        recorded=saved,
        image=saved.image,
        payload=saved.payload,
        trials=[
            schemas.RecipeTrialOut(settings=trial.settings.model_dump(), seed=trial.seed)
            for trial in saved.trials
        ],
        differences=differences,
        rule_changes=changes,
        vocabulary=schemas.VocabularyOut.current(),
    )


@router.post("/{experiment_id}/export")
def export_experiment(
    experiments: Experiments, experiment_id: str, options: schemas.ExportIn
) -> Response:
    experiment = experiments.get(experiment_id)
    if not experiment.trials:
        raise StegomineError("nothing_to_export", "Run at least one configuration first.", 422)
    data = export.collect(experiment, fingerprints=options.fingerprints)
    content = export.to_json(data) if options.format == "json" else export.to_html(data)
    return attachment(content, experiment.filename, "experiment", options.format)


@router.get("/{experiment_id}")
def get_experiment(experiments: Experiments, experiment_id: str) -> schemas.ExperimentOut:
    return schemas.ExperimentOut.of(experiments.get(experiment_id))


@router.delete("/{experiment_id}", status_code=204)
def delete_experiment(experiments: Experiments, experiment_id: str) -> None:
    experiments.remove(experiment_id)
