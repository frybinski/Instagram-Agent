import uuid
from typing import Any

from sqlalchemy import Engine, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from postloop.models.fake import FakeState


class State:
    """Key/value store in the fake_state table; every call commits, so other processes see it."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def get(self, key: str) -> Any | None:
        with Session(self.engine) as s:
            return s.scalar(select(FakeState.value).where(FakeState.key == key))

    def put(self, key: str, value: Any) -> None:
        with Session(self.engine) as s, s.begin():
            s.execute(
                insert(FakeState)
                .values(key=key, value=value)
                .on_conflict_do_update(index_elements=["key"], set_={"value": value})
            )

    def add(self, prefix: str, value: Any) -> str:
        key = f"{prefix}{uuid.uuid4().hex}"
        self.put(key, value)
        return key

    def items(self, prefix: str) -> list[tuple[str, Any]]:
        with Session(self.engine) as s:
            q = select(FakeState.key, FakeState.value).order_by(FakeState.seq)
            return [(k, v) for k, v in s.execute(q.where(FakeState.key.startswith(prefix)))]

    def delete(self, key: str) -> None:
        with Session(self.engine) as s, s.begin():
            s.execute(delete(FakeState).where(FakeState.key == key))

    def clear(self) -> None:
        with Session(self.engine) as s, s.begin():
            s.execute(delete(FakeState))
