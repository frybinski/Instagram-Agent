"""Media library: every function takes the workspace and filters by it (R4)."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.domain.errors import UserFacingError
from postloop.domain.imaging import normalize, thumbnail
from postloop.models import MediaAsset, MediaSeries
from postloop.ports import MediaSource, Storage
from postloop.ports.types import SourceRef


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
