"""Tests for redaction utilities."""

from __future__ import annotations

import pytest

from py_config.redaction import (
    REDACTED_TEXT,
    redact_dict,
    redact_string,
    redact_url,
    redact_value_if_secret,
    safe_repr,
    should_redact_key,
)


class TestShouldRedactKey:
    """Tests for should_redact_key function."""

    @pytest.mark.parametrize(
        "key",
        [
            "password",
            "PASSWORD",
            "user_password",
            "db_password_hash",
            "secret_key",
            "api_key",
            "private_key",
            "jwt_token",
            "access_token",
            "refresh_token",
        ],
    )
    def test_sensitive_keys_detected(self, key: str):
        """Test that sensitive keys are detected."""
        assert should_redact_key(key) is True

    @pytest.mark.parametrize(
        "key",
        [
            "username",
            "email",
            "name",
            "id",
            "created_at",
            "updated_at",
        ],
    )
    def test_non_sensitive_keys_not_detected(self, key: str):
        """Test that non-sensitive keys are not detected."""
        assert should_redact_key(key) is False


class TestRedactValueIfSecret:
    """Tests for redact_value_if_secret function."""

    def test_jwt_token_redacted(self):
        """Test that JWT tokens are redacted."""
        jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abc123"

        result = redact_value_if_secret(jwt)

        assert result == REDACTED_TEXT

    def test_aws_access_key_redacted(self):
        """Test that AWS access keys are redacted."""
        aws_key = "AKIAIOSFODNN7EXAMPLE"

        result = redact_value_if_secret(aws_key)

        assert result == REDACTED_TEXT

    def test_github_token_redacted(self):
        """Test that GitHub tokens are redacted."""
        github_token = "ghp_1234567890abcdefghijklmnopqrstuv"

        result = redact_value_if_secret(github_token)

        assert result == REDACTED_TEXT

    def test_normal_string_not_redacted(self):
        """Test that normal strings are not redacted."""
        normal = "this is a normal string"

        result = redact_value_if_secret(normal)

        assert result == normal


class TestRedactDict:
    """Tests for redact_dict function."""

    def test_redact_database_url_credentials_without_value_scan(self):
        """Connection URLs in config dumps must not leak passwords."""
        data = {
            "database_url": "postgresql://tomato_user:live-password@localhost:5432/tomato_db",
            "redis_url": "redis://localhost:6379",
        }
        result = redact_dict(data)
        assert "live-password" not in result["database_url"]
        assert result["redis_url"] == "redis://localhost:6379"

    def test_redact_password_field(self):
        """Test that password fields are redacted."""
        data = {"username": "user", "password": "secret123"}

        result = redact_dict(data)

        assert result["username"] == "user"
        assert result["password"] == REDACTED_TEXT

    def test_redact_nested_dict(self):
        """Test that nested dictionaries are redacted."""
        data = {
            "user": {"name": "John", "password": "secret"},
            "config": {"api_key": "abc123"},
        }

        result = redact_dict(data)

        assert result["user"]["name"] == "John"
        assert result["user"]["password"] == REDACTED_TEXT
        assert result["config"]["api_key"] == REDACTED_TEXT

    def test_redact_list_of_dicts(self):
        """Test that lists containing dicts are redacted."""
        data = {
            "users": [
                {"name": "Alice", "password": "pass1"},
                {"name": "Bob", "password": "pass2"},
            ]
        }

        result = redact_dict(data)

        assert result["users"][0]["name"] == "Alice"
        assert result["users"][0]["password"] == REDACTED_TEXT
        assert result["users"][1]["name"] == "Bob"
        assert result["users"][1]["password"] == REDACTED_TEXT

    def test_redact_values_with_pattern_matching(self):
        """Test value redaction with pattern matching."""
        data = {
            "name": "John",
            "token_field": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abc",
        }

        result = redact_dict(data, redact_values=True)

        assert result["name"] == "John"
        assert result["token_field"] == REDACTED_TEXT

    def test_non_dict_returned_unchanged(self):
        """Test that non-dict values are returned unchanged."""
        data = "not a dict"

        result = redact_dict(data)

        assert result == data


class TestRedactString:
    """Tests for redact_string function."""

    def test_redact_jwt_in_string(self):
        """Test redacting JWT token in string."""
        text = "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abc"

        result = redact_string(text)

        assert "[REDACTED]" in result
        assert "eyJhbGciOiJIUzI1NiJ9" not in result

    def test_redact_api_key_in_string(self):
        """Test redacting API key in string."""
        text = 'API_KEY="sk_test_1234567890abcdefghijklmnop"'

        result = redact_string(text)

        assert "[REDACTED]" in result

    def test_normal_text_unchanged(self):
        """Test that normal text is unchanged."""
        text = "This is normal text without secrets"

        result = redact_string(text)

        assert result == text


class TestRedactUrl:
    """Tests for redact_url function."""

    def test_redact_database_url(self):
        """Test redacting credentials from database URL."""
        url = "postgresql://user:password123@localhost:5432/db"

        result = redact_url(url)

        assert result == "postgresql://user:[REDACTED]@localhost:5432/db"
        assert "password123" not in result

    def test_redact_redis_url(self):
        """Test redacting credentials from Redis URL."""
        url = "redis://user:secret@localhost:6379/0"

        result = redact_url(url)

        assert result == "redis://user:[REDACTED]@localhost:6379/0"
        assert "secret" not in result

    def test_url_without_credentials_unchanged(self):
        """Test that URLs without credentials are unchanged."""
        url = "https://api.example.com/v1/endpoint"

        result = redact_url(url)

        assert result == url

    def test_non_string_returned_unchanged(self):
        """Test that non-string values are returned unchanged."""
        url = 12345

        result = redact_url(url)

        assert result == url


class TestSafeRepr:
    """Tests for safe_repr function."""

    def test_safe_repr_dict_with_secrets(self):
        """Test safe representation of dict with secrets."""
        obj = {"username": "user", "password": "secret", "api_key": "key123"}

        result = safe_repr(obj)

        assert "user" in result
        assert "secret" not in result
        assert "key123" not in result
        assert REDACTED_TEXT in result

    def test_safe_repr_string_with_jwt(self):
        """Test safe representation of string with JWT."""
        obj = "Token: eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abc"

        result = safe_repr(obj)

        assert "Token:" in result
        assert REDACTED_TEXT in result
        assert "eyJhbGciOiJIUzI1NiJ9" not in result

    def test_safe_repr_truncates_long_strings(self):
        """Test that long strings are truncated."""
        obj = "a" * 200

        result = safe_repr(obj, max_length=50)

        assert len(result) <= 50
        assert result.endswith("...")

    def test_safe_repr_normal_object(self):
        """Test safe representation of normal object."""
        obj = {"name": "test", "value": 123}

        result = safe_repr(obj)

        assert "name" in result
        assert "test" in result
        assert "123" in result
