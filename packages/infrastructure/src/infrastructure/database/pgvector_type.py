"""Minimal pgvector column type so embeddings can be stored without a new package."""

from __future__ import annotations

from typing import Any

from sqlalchemy.engine import Dialect
from sqlalchemy.types import UserDefinedType


class Vector(UserDefinedType[list[float]]):
    """PostgreSQL ``vector(n)`` column used by the semantic cache."""

    cache_ok = True

    def __init__(self, dimensions: int) -> None:
        if dimensions <= 0:
            raise ValueError("Vector dimensions must be positive")
        self.dimensions = dimensions

    def get_col_spec(self, **_: Any) -> str:
        return f"vector({self.dimensions})"

    def bind_processor(self, dialect: Dialect) -> Any:
        def process(value: list[float] | None) -> str | None:
            if value is None:
                return None
            if len(value) != self.dimensions:
                raise ValueError(
                    f"Expected embedding with {self.dimensions} dimensions, got {len(value)}"
                )
            return "[" + ",".join(repr(float(item)) for item in value) + "]"

        return process

    def result_processor(self, dialect: Dialect, coltype: object) -> Any:
        def process(value: object) -> list[float] | None:
            if value is None:
                return None
            if isinstance(value, str):
                inner = value.strip()[1:-1]
                if not inner:
                    return []
                return [float(part) for part in inner.split(",")]
            return [float(item) for item in value]  # type: ignore[union-attr]

        return process
