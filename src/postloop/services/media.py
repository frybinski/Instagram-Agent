"""Media library: every function takes the workspace and filters by it (R4)."""

import uuid
from dataclasses import dataclass

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.domain.errors import UserFacingError
from postloop.domain.imaging import normalize, thumbnail
from postloop.learning.schema import SCHEMA, VERSION
from postloop.models import AssetTag, MediaAsset, MediaSeries
from postloop.ports import MediaSource, ModelGateway, Storage
from postloop.ports.types import SourceRef, TagRequest

LOW_CONFIDENCE = 0.6  # below it the page asks the user to check the tag
MAX_TEMPORARY_FAILURES = 6  # with the catch-up run every 5 minutes: about half an hour
# Refused before any request went out, so asking again costs nothing.
FREE_TO_RETRY = ("budget.what", "ai.missing.what", "ai.unavailable.what")


class NotThereYet(Exception):
    """The picture's row is not committed yet (or is gone): its upload may still be running."""


@dataclass
class AddResult:
    filename: str
    asset: MediaAsset | None = None  # the new picture, or the one that was there already
    duplicate: bool = False
    error: UserFacingError | None = None


def _existing(db: Session, workspace_id: uuid.UUID, sha256: str) -> MediaAsset | None:
    return db.scalar(
        select(MediaAsset).where(
            MediaAsset.workspace_id == workspace_id, MediaAsset.sha256 == sha256
        )
    )


def add_files(
    db: Session,
    storage: Storage,
    workspace_id: uuid.UUID,
    source: MediaSource,
    refs: list[SourceRef],
    together: bool = False,
) -> list[AddResult]:
    """Converts, detects duplicates, stores. One bad file never stops the others."""
    results: list[AddResult] = []
    for ref in refs:
        file = source.fetch(ref)
        try:
            img = normalize(file.data)
        except UserFacingError as err:
            results.append(AddResult(file.filename, error=err))
            continue
        asset = MediaAsset(
            workspace_id=workspace_id,
            sha256=img.sha256,
            original_filename=file.filename[:255],
            source=file.origin,
            width=img.width,
            height=img.height,
        )
        try:
            with db.begin_nested():  # the unique constraint decides, also for two uploads at once
                db.add(asset)
        except IntegrityError:
            results.append(AddResult(file.filename, _existing(db, workspace_id, img.sha256), True))
            continue
        asset.jpeg_key, asset.thumb_key = asset.key("original.jpg"), asset.key("thumb.jpg")
        storage.put(asset.jpeg_key, img.jpeg, "image/jpeg")
        storage.put(asset.thumb_key, thumbnail(img.jpeg), "image/jpeg")
        asset.status = "ready"
        results.append(AddResult(file.filename, asset))
    new = [r.asset.id for r in results if r.asset and not r.duplicate]
    if together:
        make_series(db, workspace_id, new)
    return results


def get_asset(db: Session, workspace_id: uuid.UUID, asset_id: uuid.UUID) -> MediaAsset | None:
    return db.scalar(
        select(MediaAsset).where(MediaAsset.id == asset_id, MediaAsset.workspace_id == workspace_id)
    )


def list_assets(
    db: Session, workspace_id: uuid.UUID, series_id: uuid.UUID | None = None
) -> list[MediaAsset]:
    q = select(MediaAsset).where(
        MediaAsset.workspace_id == workspace_id, MediaAsset.status == "ready"
    )
    if series_id:
        q = q.where(MediaAsset.series_id == series_id).order_by(MediaAsset.series_position)
    return list(db.scalars(q.order_by(MediaAsset.created_at.desc(), MediaAsset.original_filename)))


def make_series(
    db: Session, workspace_id: uuid.UUID, asset_ids: list[uuid.UUID]
) -> MediaSeries | None:
    """Puts the given pictures of this workspace into one new series, in the given order."""
    found = {
        a.id: a
        for a in db.scalars(
            select(MediaAsset).where(
                MediaAsset.workspace_id == workspace_id, MediaAsset.id.in_(asset_ids)
            )
        )
    }
    members = [found[i] for i in dict.fromkeys(asset_ids) if i in found]
    if len(members) < 2:
        return None
    series = MediaSeries(workspace_id=workspace_id)
    db.add(series)
    db.flush()
    for position, asset in enumerate(members):
        asset.series_id, asset.series_position = series.id, position
    return series


def dissolve_series(db: Session, workspace_id: uuid.UUID, series_id: uuid.UUID) -> None:
    mine = (MediaSeries.id == series_id, MediaSeries.workspace_id == workspace_id)
    series = db.scalar(select(MediaSeries).where(*mine))
    if series is None:
        return
    db.execute(
        update(MediaAsset)
        .where(MediaAsset.series_id == series_id, MediaAsset.workspace_id == workspace_id)
        .values(series_id=None, series_position=None)
    )
    db.delete(series)


def delete_asset(
    db: Session, storage: Storage, workspace_id: uuid.UUID, asset_id: uuid.UUID, user_id: uuid.UUID
) -> bool:
    asset = get_asset(db, workspace_id, asset_id)
    if asset is None:
        return False
    # Once posts exist (M3-01): refuse while the picture is in an open or published post.
    for key in (asset.jpeg_key, asset.thumb_key):
        if key:
            storage.delete(key)
    write_audit(
        db, workspace_id, "media.deleted", "media_asset", asset.id, user_id,
        {"sha256": asset.sha256, "filename": asset.original_filename},
    )  # fmt: skip
    db.delete(asset)
    return True


# --- tags ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Tag:
    value: str
    origin: str  # "human" or "model"
    confidence: float | None

    @property
    def please_check(self) -> bool:
        return self.origin == "model" and (self.confidence or 0) < LOW_CONFIDENCE


def effective_tags(
    db: Session, workspace_id: uuid.UUID, asset_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, Tag]]:
    """The one place that decides which tag counts (R9): the human's row, else the model's."""
    rows = db.scalars(
        select(AssetTag).where(
            AssetTag.workspace_id == workspace_id,
            AssetTag.asset_id.in_(asset_ids),
            AssetTag.schema_version == VERSION,
        )
    )
    out: dict[uuid.UUID, dict[str, Tag]] = {i: {} for i in asset_ids}
    for row in rows:
        if row.origin == "human" or row.feature not in out[row.asset_id]:
            out[row.asset_id][row.feature] = Tag(row.value, row.origin, row.confidence)
    return out


def _set_tag(
    db: Session, asset: MediaAsset, value: str, origin: str, confidence: float | None
) -> None:
    if value not in SCHEMA["motif"]:
        raise ValueError(f"not a motif of schema {VERSION}: {value!r}")
    row = db.scalar(
        select(AssetTag).where(
            AssetTag.asset_id == asset.id,
            AssetTag.feature == "motif",
            AssetTag.schema_version == VERSION,
            AssetTag.origin == origin,
        )
    ) or AssetTag(
        workspace_id=asset.workspace_id,
        asset_id=asset.id,
        feature="motif",
        schema_version=VERSION,
        origin=origin,
    )
    row.value, row.confidence = value, confidence
    db.add(row)


def tag_asset(
    db: Session,
    storage: Storage,
    models: ModelGateway,
    workspace_id: uuid.UUID,
    asset_id: uuid.UUID,
) -> None:
    """Asks the tagger and writes the model's row only. Safe to run twice."""
    asset = get_asset(db, workspace_id, asset_id)
    if asset is None or asset.jpeg_key is None:
        raise NotThereYet(asset_id)  # the job tries again in a moment
    key = asset.jpeg_key
    result = models.tag_image(workspace_id, TagRequest(asset.sha256, lambda: storage.get(key)))
    if not 0 <= result.confidence <= 1:
        raise ValueError(f"confidence out of range: {result.confidence!r}")
    _set_tag(db, asset, result.motif, "model", result.confidence)
    asset.description, asset.tag_error, asset.tag_attempts = result.description, None, 0


def set_tag_error(
    db: Session, workspace_id: uuid.UUID, asset_id: uuid.UUID, err: UserFacingError
) -> None:
    """Tagging gave up for a reason the user has to act on; shown at the picture."""
    asset = get_asset(db, workspace_id, asset_id)
    if asset is not None:
        asset.tag_error = {"what": err.what, "tried": err.tried, "todo": err.todo}


def note_temporary_failure(
    db: Session, workspace_id: uuid.UUID, asset_id: uuid.UUID, err: UserFacingError
) -> bool:
    """Counts a failure that may pass by itself. True once it happened too often in a row:
    the picture then shows the message and waits for "detect again"."""
    asset = get_asset(db, workspace_id, asset_id)
    if asset is None:
        return True
    asset.tag_attempts += 1
    if asset.tag_attempts < MAX_TEMPORARY_FAILURES:
        return False
    asset.tag_error = {"what": err.what, "tried": err.tried, "todo": err.todo}
    return True


def correct_motif(db: Session, workspace_id: uuid.UUID, asset_id: uuid.UUID, value: str) -> bool:
    """The user's correction: its own row, which re-tagging never touches (R9)."""
    asset = get_asset(db, workspace_id, asset_id)
    if asset is None or value not in SCHEMA["motif"]:
        return False
    _set_tag(db, asset, value, "human", None)
    return True


def forget_model_tag(db: Session, workspace_id: uuid.UUID, asset_id: uuid.UUID) -> bool:
    """Before "detect again": the picture counts as untagged by the model until the job ran."""
    asset = get_asset(db, workspace_id, asset_id)
    if asset is None:
        return False
    asset.tag_error, asset.tag_attempts = None, 0
    db.execute(
        delete(AssetTag).where(
            AssetTag.workspace_id == workspace_id,
            AssetTag.asset_id == asset_id,
            AssetTag.origin == "model",
        )
    )
    return True


def untagged_assets(db: Session, limit: int = 50) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """(workspace, picture) of ready pictures the model has not tagged yet, across workspaces:
    only for the catch-up job, which then works on each one inside its workspace.
    Pictures that gave up wait for "detect again", except where trying again is free and may
    succeed by now (monthly limit, no key yet); those come after the ones never tried. Within
    both groups the choice is random, so no workspace can crowd out the others for good."""
    tagged = exists().where(
        AssetTag.asset_id == MediaAsset.id,
        AssetTag.origin == "model",
        AssetTag.schema_version == VERSION,
    )
    waiting = MediaAsset.tag_error["what"].astext.in_(FREE_TO_RETRY)
    rows = db.execute(
        select(MediaAsset.workspace_id, MediaAsset.id)
        .where(
            MediaAsset.status == "ready",
            MediaAsset.tag_error.is_(None) | waiting,
            ~tagged,
        )
        .order_by(MediaAsset.tag_error.is_not(None), func.random())
        .limit(limit)
    )
    return [(ws, asset) for ws, asset in rows]
