import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from postloop.models import AssetTag, MediaAsset
from tests.integration.conftest import make_workspace


def asset(db: Session, ws_id: object, sha: str = "a" * 64) -> MediaAsset:
    a = MediaAsset(workspace_id=ws_id, sha256=sha, original_filename="x.jpg", source="upload")
    db.add(a)
    db.flush()
    return a


def test_same_picture_twice_only_within_one_workspace(db: Session) -> None:
    one, two = make_workspace(db, "Eins"), make_workspace(db, "Zwei")
    asset(db, one.id)
    asset(db, two.id)  # the same file in another workspace is fine
    with pytest.raises(IntegrityError):
        asset(db, one.id)


def test_storage_keys_always_start_with_the_workspace(db: Session) -> None:
    ws = make_workspace(db)
    a = MediaAsset(workspace_id=ws.id, sha256="b" * 64, original_filename="x.jpg", source="upload")
    with pytest.raises(ValueError):
        a.key("original.jpg")  # no id yet
    db.add(a)
    db.flush()
    assert a.key("original.jpg") == f"ws/{ws.id}/assets/{a.id}/original.jpg"
    assert a.status == "processing"


def test_one_tag_per_picture_feature_version_and_origin(db: Session) -> None:
    ws = make_workspace(db)
    a = asset(db, ws.id)

    def tag(origin: str, value: str) -> None:
        db.add(
            AssetTag(
                workspace_id=ws.id,
                asset_id=a.id,
                feature="motif",
                value=value,
                origin=origin,
                schema_version=1,
            )
        )
        db.flush()

    tag("model", "produkt")
    tag("human", "person")  # the correction lives next to the model's row
    with pytest.raises(IntegrityError):
        tag("model", "ort")
