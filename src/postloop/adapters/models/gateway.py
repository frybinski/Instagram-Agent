"""The one way to a model (R15): resolve the role, check the monthly limit, call, log the cost."""

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from postloop.adapters.models.anthropic import (
    FAMILY,
    MAX_INPUT_TOKENS,
    MAX_OUTPUT_TOKENS,
    AnthropicProvider,
)
from postloop.domain.errors import TemporaryError, UserFacingError
from postloop.domain.imaging import thumbnail
from postloop.learning.schema import SCHEMA
from postloop.models import Connection, ModelPreset, ModelPrice, UsageLog, Workspace
from postloop.ports import Clock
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
from postloop.secrets import SecretBox

DEFAULT_PRESET = "balanced"
TAGGER_PROMPT = "tagger_v1"
TAG_EDGE = 1024  # sent size; the docs advise shrinking pictures to keep their token cost down
MODEL_LIST_TTL = timedelta(hours=1)
MTOK = Decimal(1_000_000)
TAG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "motif": {"type": "string", "enum": list(SCHEMA["motif"])},
        "confidence": {"type": "number"},
        "description": {"type": "string"},
    },
    "required": ["motif", "confidence", "description"],
    "additionalProperties": False,
}
ProviderFactory = Callable[[str], AnthropicProvider]

# connection id -> (fetched at, model ids): the provider's list, re-read once an hour
_model_lists: dict[uuid.UUID, tuple[datetime, list[str]]] = {}


def month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class Gateway:
    def __init__(
        self,
        engine: Engine,
        clock: Clock,
        box: SecretBox,
        providers: dict[str, ProviderFactory] | None = None,
    ) -> None:
        self.engine, self.clock, self.box = engine, clock, box
        self.providers = providers or {"anthropic": AnthropicProvider}

    # --- resolution ---------------------------------------------------------------------------
    def _models(self, conn: Connection, provider: AnthropicProvider) -> list[str]:
        now = self.clock.now()
        cached = _model_lists.get(conn.id)
        if cached is None or now - cached[0] > MODEL_LIST_TTL:
            cached = _model_lists[conn.id] = (now, provider.list_models())
        return cached[1]

    def _resolve(
        self, db: Session, ws: Workspace, role: str
    ) -> tuple[AnthropicProvider, str, str, ModelPrice]:
        """First candidate of the preset with a valid key, a model the provider lists and a
        known price (ARCHITEKTUR.md section 10)."""
        preset = db.scalar(
            select(ModelPreset).where(ModelPreset.id == ws.model_preset_id)
            if ws.model_preset_id
            else select(ModelPreset).where(ModelPreset.name == DEFAULT_PRESET)
        )
        for candidate in preset.roles.get(role, []) if preset else []:
            name, model = candidate["provider"], candidate["model"]
            conn = db.scalar(
                select(Connection).where(
                    Connection.workspace_id == ws.id,
                    Connection.kind == name,
                    Connection.status == "ok",
                )
            )
            price = db.scalar(
                select(ModelPrice).where(ModelPrice.provider == name, ModelPrice.model == model)
            )
            if conn is None or price is None or name not in self.providers:
                continue
            provider = self.providers[name](self.box.decrypt(conn.secret_encrypted))
            if model in self._models(conn, provider):
                return provider, name, model, price
        raise UserFacingError("ai.missing.what", "ai.missing.tried", "ai.missing.todo", status=409)

    def _check_budget(self, db: Session, ws: Workspace, price: ModelPrice) -> None:
        """Refuses before the call if even its dearest outcome would pass the monthly limit."""
        spent = db.scalar(
            select(func.coalesce(func.sum(UsageLog.cost_usd), 0)).where(
                UsageLog.workspace_id == ws.id,
                UsageLog.created_at >= month_start(self.clock.now()),
            )
        )
        worst = (
            MAX_INPUT_TOKENS * price.input_usd_per_mtok
            + MAX_OUTPUT_TOKENS * price.output_usd_per_mtok
        ) / MTOK
        if Decimal(spent or 0) + worst > Decimal(ws.monthly_budget_usd):
            raise UserFacingError("budget.what", "budget.tried", "budget.todo", status=402)

    def _log(self, ws_id: uuid.UUID, role: str, provider: str, model: str, **values: Any) -> None:
        with Session(self.engine) as db, db.begin():  # own transaction: the cost is real
            db.add(
                UsageLog(
                    workspace_id=ws_id,
                    created_at=self.clock.now(),
                    role=role,
                    provider=provider,
                    model=model,
                    prompt_version=TAGGER_PROMPT,
                    **values,
                )
            )

    # --- port ---------------------------------------------------------------------------------
    def tag_image(self, ws: uuid.UUID, req: TagRequest) -> TagResult:
        prompt = (Path(__file__).parents[2] / "prompts" / f"{TAGGER_PROMPT}.md").read_text()
        jpeg = thumbnail(req.load(), TAG_EDGE)
        for _attempt in (1, 2):  # one repeat after an unusable answer
            with Session(self.engine) as db:
                workspace = db.get_one(Workspace, ws)
                provider, name, model, price = self._resolve(db, workspace, "tagger")
                self._check_budget(db, workspace, price)
            try:
                answer = provider.tag(model, jpeg, prompt, TAG_SCHEMA)
            except UserFacingError as err:
                self._log(ws, "tagger", name, model, ok=False, detail=err.details)
                raise
            data = answer.data or {}
            usable = (
                data.get("motif") in SCHEMA["motif"]
                and isinstance(data.get("confidence"), int | float)
                and 0 <= data["confidence"] <= 1
                and isinstance(data.get("description"), str)
            )
            cost = (
                answer.input_tokens * price.input_usd_per_mtok
                + answer.output_tokens * price.output_usd_per_mtok
            ) / MTOK
            self._log(
                ws,
                "tagger",
                name,
                answer.model,
                input_tokens=answer.input_tokens,
                output_tokens=answer.output_tokens,
                cost_usd=cost,
                ok=usable,
            )
            if usable:
                return TagResult(data["motif"], float(data["confidence"]), data["description"])
        raise UserFacingError("ai.answer.what", "ai.answer.tried", "ai.answer.todo", status=502)

    def list_models(self, ws: uuid.UUID, provider: Provider) -> list[ModelInfo]:
        with Session(self.engine) as db:
            conn = db.scalar(
                select(Connection).where(Connection.workspace_id == ws, Connection.kind == provider)
            )
            if conn is None or provider not in self.providers:
                return []
            client = self.providers[provider](self.box.decrypt(conn.secret_encrypted))
            return [ModelInfo(m, provider, FAMILY) for m in self._models(conn, client)]

    def check_key(self, provider: Provider, secret: str) -> KeyCheck:
        if provider not in self.providers:
            return KeyCheck(False, "unknown provider")
        try:
            self.providers[provider](secret).list_models()
        except TemporaryError:
            raise  # says nothing about the key
        except UserFacingError as err:
            return KeyCheck(False, err.what)
        return KeyCheck(True)

    def write_caption(self, ws: uuid.UUID, req: WriteRequest) -> CaptionDraft:
        raise NotImplementedError("writer comes with M3-04")

    def judge_caption(self, ws: uuid.UUID, req: JudgeRequest) -> JudgeVerdict:
        raise NotImplementedError("judge comes with M3-04")
