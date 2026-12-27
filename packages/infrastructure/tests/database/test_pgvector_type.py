"""pgvector UserDefinedType helpers used by the semantic cache."""

from __future__ import annotations

import pytest

from infrastructure.database.pgvector_type import Vector


def test_vector_column_spec_includes_dimensions() -> None:
    assert Vector(3072).get_col_spec() == "vector(3072)"


def test_vector_rejects_non_positive_dimensions() -> None:
    with pytest.raises(ValueError, match="positive"):
        Vector(0)


def test_vector_bind_and_result_round_trip() -> None:
    vector = Vector(3)
    bound = vector.bind_processor(None)([0.1, 0.2, 0.3])
    assert bound is not None
    assert bound.startswith("[")
    restored = vector.result_processor(None, None)(bound)
    assert restored == pytest.approx([0.1, 0.2, 0.3])


def test_vector_bind_rejects_wrong_dimension() -> None:
    with pytest.raises(ValueError, match="3072"):
        Vector(3072).bind_processor(None)([0.1, 0.2])
