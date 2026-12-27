"""Tests for ValueObject base class."""

from dataclasses import dataclass

from shared.primitives.value_object import ValueObject


@dataclass(frozen=True)
class TestValueObject(ValueObject):
    """Test value object for unit tests."""

    name: str
    count: int


class TestValueObjectClass:
    """Test cases for ValueObject base class."""

    def test_equality_same_attributes(self) -> None:
        """Test that value objects with same attributes are equal."""
        obj1 = TestValueObject(name="test", count=42)
        obj2 = TestValueObject(name="test", count=42)
        assert obj1 == obj2

    def test_inequality_different_attributes(self) -> None:
        """Test that value objects with different attributes are not equal."""
        obj1 = TestValueObject(name="test", count=42)
        obj2 = TestValueObject(name="test", count=43)
        assert obj1 != obj2

    def test_hash_same_attributes(self) -> None:
        """Test that value objects with same attributes have same hash."""
        obj1 = TestValueObject(name="test", count=42)
        obj2 = TestValueObject(name="test", count=42)
        assert hash(obj1) == hash(obj2)

    def test_hash_different_attributes(self) -> None:
        """Test that value objects with different attributes have different hashes."""
        obj1 = TestValueObject(name="test", count=42)
        obj2 = TestValueObject(name="test", count=43)
        assert hash(obj1) != hash(obj2)

    def test_repr_representation(self) -> None:
        """Test repr representation of value object."""
        obj = TestValueObject(name="test", count=42)
        repr_str = repr(obj)
        assert "TestValueObject" in repr_str
        assert "name='test'" in repr_str
        assert "count=42" in repr_str

    def test_can_use_in_set(self) -> None:
        """Test that value objects can be used in sets."""
        obj1 = TestValueObject(name="test", count=42)
        obj2 = TestValueObject(name="test", count=42)
        obj3 = TestValueObject(name="test", count=43)
        obj_set = {obj1, obj2, obj3}
        assert len(obj_set) == 2

    def test_can_use_as_dict_key(self) -> None:
        """Test that value objects can be used as dict keys."""
        obj1 = TestValueObject(name="test", count=42)
        obj2 = TestValueObject(name="test", count=42)
        obj3 = TestValueObject(name="test", count=43)
        data = {obj1: "value1", obj3: "value3"}
        assert data[obj2] == "value1"

    def test_immutability(self) -> None:
        """Test that value objects are immutable."""
        obj = TestValueObject(name="test", count=42)
        try:
            obj.name = "modified"  # type: ignore[misc]
            assert False, "Should not be able to modify value object"
        except AttributeError:
            pass
