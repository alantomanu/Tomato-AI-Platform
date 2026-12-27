"""Tests for Identifier base class."""

from dataclasses import dataclass

from shared.primitives.identifier import Identifier


@dataclass(frozen=True)
class TestId(Identifier):
    """Test identifier for unit tests."""

    value: str


class TestIdentifier:
    """Test cases for Identifier base class."""

    def test_equality_same_value(self) -> None:
        """Test that identifiers with same value are equal."""
        id1 = TestId(value="test_123")
        id2 = TestId(value="test_123")
        assert id1 == id2

    def test_inequality_different_value(self) -> None:
        """Test that identifiers with different values are not equal."""
        id1 = TestId(value="test_123")
        id2 = TestId(value="test_456")
        assert id1 != id2

    def test_hash_same_value(self) -> None:
        """Test that identifiers with same value have same hash."""
        id1 = TestId(value="test_123")
        id2 = TestId(value="test_123")
        assert hash(id1) == hash(id2)

    def test_hash_different_value(self) -> None:
        """Test that identifiers with different values have different hashes."""
        id1 = TestId(value="test_123")
        id2 = TestId(value="test_456")
        assert hash(id1) != hash(id2)

    def test_string_representation(self) -> None:
        """Test string representation of identifier."""
        id1 = TestId(value="test_123")
        assert str(id1) == "test_123"

    def test_repr_representation(self) -> None:
        """Test repr representation of identifier."""
        id1 = TestId(value="test_123")
        assert repr(id1) == "TestId(value='test_123')"

    def test_can_use_in_set(self) -> None:
        """Test that identifiers can be used in sets."""
        id1 = TestId(value="test_123")
        id2 = TestId(value="test_123")
        id3 = TestId(value="test_456")
        id_set = {id1, id2, id3}
        assert len(id_set) == 2

    def test_can_use_as_dict_key(self) -> None:
        """Test that identifiers can be used as dict keys."""
        id1 = TestId(value="test_123")
        id2 = TestId(value="test_123")
        id3 = TestId(value="test_456")
        data = {id1: "value1", id3: "value3"}
        assert data[id2] == "value1"

    def test_immutability(self) -> None:
        """Test that identifiers are immutable."""
        id1 = TestId(value="test_123")
        try:
            id1.value = "test_456"  # type: ignore[misc]
            assert False, "Should not be able to modify identifier"
        except AttributeError:
            pass
