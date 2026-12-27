"""Tests for value objects."""

import pytest

from domain.value_objects import (
    Percentage,
    PlatformUserId,
    Score,
)


class TestIdentifiers:
    """Tests for strongly-typed identifiers."""

    def test_platform_user_id_creation(self):
        """Test creating a platform_user ID."""
        platform_user_id = PlatformUserId("user-123")
        assert platform_user_id.value == "user-123"
        assert str(platform_user_id) == "user-123"

    def test_platform_user_id_generate(self):
        """Test generating a unique platform_user ID."""
        id1 = PlatformUserId.generate()
        id2 = PlatformUserId.generate()
        assert id1 != id2

    def test_platform_user_id_equality(self):
        """Test platform_user ID equality."""
        id1 = PlatformUserId("user-123")
        id2 = PlatformUserId("user-123")
        id3 = PlatformUserId("user-456")

        assert id1 == id2
        assert id1 != id3

    def test_platform_user_id_hashable(self):
        """Test that platform_user ID can be used in sets."""
        id1 = PlatformUserId("user-123")
        id2 = PlatformUserId("user-123")
        id3 = PlatformUserId("user-456")

        id_set = {id1, id2, id3}
        assert len(id_set) == 2

    def test_platform_user_id_validation(self):
        """Test platform_user ID validation."""
        with pytest.raises(ValueError, match="must be a non-empty string"):
            PlatformUserId("")

        with pytest.raises(ValueError, match="cannot be whitespace only"):
            PlatformUserId("   ")


class TestPercentage:
    """Tests for Percentage value object."""

    def test_percentage_creation(self):
        """Test creating a percentage."""
        pct = Percentage(85.5)
        assert pct.value == 85.5

    def test_percentage_as_decimal(self):
        """Test converting percentage to decimal."""
        pct = Percentage(85.0)
        assert pct.as_decimal() == 0.85

    def test_percentage_is_passing(self):
        """Test checking if percentage is passing."""
        passing = Percentage(75.0)
        failing = Percentage(55.0)

        assert passing.is_passing(60.0)
        assert not failing.is_passing(60.0)

    def test_percentage_validation(self):
        """Test percentage validation."""
        with pytest.raises(ValueError, match="must be between 0 and 100"):
            Percentage(-5.0)

        with pytest.raises(ValueError, match="must be between 0 and 100"):
            Percentage(105.0)

    def test_percentage_comparison(self):
        """Test percentage comparison operators."""
        pct1 = Percentage(75.0)
        pct2 = Percentage(85.0)
        pct3 = Percentage(75.0)

        assert pct1 < pct2
        assert pct2 > pct1
        assert pct1 <= pct3
        assert pct1 >= pct3
        assert pct1 == pct3

    def test_percentage_string_representation(self):
        """Test percentage string formatting."""
        pct = Percentage(85.5)
        assert str(pct) == "85.50%"


class TestScore:
    """Tests for Score value object."""

    def test_score_creation(self):
        """Test creating a score."""
        score = Score(85.0, 100.0)
        assert score.points == 85.0
        assert score.max_points == 100.0

    def test_score_as_percentage(self):
        """Test converting score to percentage."""
        score = Score(85.0, 100.0)
        percentage = score.as_percentage()
        assert percentage.value == 85.0

    def test_score_is_passing(self):
        """Test checking if score is passing."""
        passing_score = Score(75.0, 100.0)
        failing_score = Score(50.0, 100.0)

        assert passing_score.is_passing(60.0)
        assert not failing_score.is_passing(60.0)

    def test_score_is_perfect(self):
        """Test checking if score is perfect."""
        perfect = Score(100.0, 100.0)
        not_perfect = Score(99.0, 100.0)

        assert perfect.is_perfect()
        assert not not_perfect.is_perfect()

    def test_score_validation(self):
        """Test score validation."""
        with pytest.raises(ValueError, match="Max points must be positive"):
            Score(50.0, 0.0)

        with pytest.raises(ValueError, match="Points cannot be negative"):
            Score(-10.0, 100.0)

        with pytest.raises(ValueError, match="cannot exceed max points"):
            Score(110.0, 100.0)

    def test_score_string_representation(self):
        """Test score string formatting."""
        score = Score(85.0, 100.0)
        assert "85.0/100.0" in str(score)
        assert "85.00%" in str(score)
