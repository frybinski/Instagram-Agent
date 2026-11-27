"""Demo data: workspace "Demo-Shop" with an owner, an approver and 20 tagged pictures.
Repeatable. FAKE_MODE only."""

import io

from PIL import Image, ImageDraw
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from postloop.config import get_settings
from postloop.db.audit import write_audit
from postloop.db.session import get_engine
from postloop.models import MediaAsset, Membership, User, Workspace
from postloop.ports.types import SourceFile, SourceRef
from postloop.services import media
from postloop.wiring import Ports, build_ports

DEMO_SHOP = "Demo-Shop"
MEMBERS = [("demo-inhaber@example.com", "owner"), ("demo-freigeber@example.com", "approver")]
SIZES = [(1200, 1200), (1200, 1500), (1600, 900), (900, 1200), (1500, 1000)]
COLOURS = ["#f4a261", "#2a9d8f", "#e76f51", "#264653", "#e9c46a", "#8ab17d", "#b5838d"]


def demo_pictures() -> dict[str, bytes]:
    """20 drawn pictures (shapes, colours, aspect ratios); no photos of anyone or anything."""
    out = {}
    for i in range(20):
        w, h = SIZES[i % len(SIZES)]
        img = Image.new("RGB", (w, h), COLOURS[i % len(COLOURS)])
        draw, ink = ImageDraw.Draw(img), COLOURS[(i + 3) % len(COLOURS)]
        box = (w // 4, h // 4, 3 * w // 4, 3 * h // 4)
        if i % 4 == 0:
            draw.ellipse(box, fill=ink)
        elif i % 4 == 1:
            draw.rectangle(box, fill=ink)
        elif i % 4 == 2:
            draw.polygon(
                [(w // 2, h // 5), (w // 5, 4 * h // 5), (4 * w // 5, 4 * h // 5)], fill=ink
            )
        else:
            draw.ellipse((w // 8, h // 3, w // 2, 2 * h // 3), fill=ink)
            draw.ellipse((w // 2, h // 3, 7 * w // 8, 2 * h // 3), fill="white")
        data = io.BytesIO()
        img.save(data, "JPEG", quality=85)
        out[f"demo-{i + 1:02d}.jpg"] = data.getvalue()
    return out


class Generated:
    """MediaSource for the pictures drawn above."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    def fetch(self, ref: SourceRef) -> SourceFile:
        return SourceFile(self.files[ref.ref], ref.ref, "upload")


def seed(engine: Engine, ports: Ports | None = None) -> None:
    ports = ports or build_ports(get_settings(), engine)
    with Session(engine) as s, s.begin():
        ws = s.scalar(select(Workspace).where(Workspace.name == DEMO_SHOP))
        if ws is None:
            ws = Workspace(name=DEMO_SHOP)
            s.add(ws)
            s.flush()
            write_audit(s, ws.id, "workspace.created", "workspace", ws.id, note="seed")
        for email, role in MEMBERS:
            user = s.scalar(select(User).where(User.email == email)) or User(email=email)
            s.add(user)
            s.flush()
            has = s.scalar(
                select(Membership).where(
                    Membership.workspace_id == ws.id, Membership.user_id == user.id
                )
            )
            if has is None:
                s.add(Membership(workspace_id=ws.id, user_id=user.id, role=role))
        # Pictures by file name, so a second run (or a newer Pillow) adds nothing twice.
        there = set(
            s.scalars(select(MediaAsset.original_filename).where(MediaAsset.workspace_id == ws.id))
        )
        source = Generated(demo_pictures())
        missing = [SourceRef("upload", name) for name in source.files if name not in there]
        media.add_files(s, ports.storage, ws.id, source, missing)
        s.flush()
        for workspace_id, asset_id in media.untagged_assets(s, limit=1000):
            if workspace_id == ws.id:  # tagged right here, so the demo does not wait for the worker
                media.tag_asset(s, ports.storage, ports.models, ws.id, asset_id)


if __name__ == "__main__":
    if get_settings().fake_mode:
        seed(get_engine())
        print("Demo data ready.")
    else:
        print("FAKE_MODE is off: no demo data.")
