import hashlib
from uuid import UUID

from sqlalchemy import Engine

from postloop.adapters.fake.state import State
from postloop.learning.schema import SCHEMA
from postloop.ports.types import (
    CaptionDraft,
    JudgeRequest,
    JudgeVerdict,
    KeyCheck,
    ModelInfo,
    Provider,
    TagRequest,
    TagResult,
    WriteRequest,
)

CRITERIA = ["ton", "klarheit", "marke"]


def _h(s: str) -> int:
    return int(hashlib.sha256(s.encode()).hexdigest()[:8], 16)


class FakeModelGateway:
    def __init__(self, engine: Engine) -> None:
        self.state = State(engine)

    def _count(self, name: str) -> None:
        self.state.put(f"gw:{name}", (self.state.get(f"gw:{name}") or 0) + 1)

    def calls(self, name: str) -> int:
        return int(self.state.get(f"gw:{name}") or 0)

    def tag_image(self, ws: UUID, req: TagRequest) -> TagResult:
        self._count("tag_image")
        h = _h(req.image_sha256)
        motifs = SCHEMA["motif"]
        return TagResult(motifs[h % len(motifs)], 0.5 + (h % 50) / 100, "Ein Foto aus dem Shop.")

    def write_caption(self, ws: UUID, req: WriteRequest) -> CaptionDraft:
        self._count("write_caption")
        return CaptionDraft(f"Neu bei uns: {req.brief}", ["#neu", "#shop"], f"Bild zu: {req.brief}")

    def judge_caption(self, ws: UUID, req: JudgeRequest) -> JudgeVerdict:
        self._count("judge_caption")
        h = _h(req.text)
        scores = {c: 1 + (h >> (3 * n)) % 5 for n, c in enumerate(CRITERIA)}
        return JudgeVerdict(scores, "Fake-Urteil")

    def list_models(self, ws: UUID, provider: Provider) -> list[ModelInfo]:
        return [ModelInfo(f"{provider}/fake-{f}", provider, f) for f in ("alpha", "beta")]

    def check_key(self, provider: Provider, secret: str) -> KeyCheck:
        return KeyCheck(bool(secret), "" if secret else "leer")
