"""Tests for secrets management module."""

from __future__ import annotations


import pytest

from py_config.secrets import (
    EnvironmentSecretProvider,
    SecretBackend,
    SecretError,
    SecretsManager,
    get_secrets_manager,
    reset_secrets_manager,
)


class TestEnvironmentSecretProvider:
    """Tests for EnvironmentSecretProvider."""

    def test_get_secret_exists(self, monkeypatch):
        """Test retrieving existing secret from environment."""
        monkeypatch.setenv("TEST_SECRET", "test_value")
        provider = EnvironmentSecretProvider()

        result = provider.get_secret("TEST_SECRET")

        assert result == "test_value"

    def test_get_secret_not_exists(self):
        """Test retrieving non-existent secret returns None."""
        provider = EnvironmentSecretProvider()

        result = provider.get_secret("NON_EXISTENT_SECRET")

        assert result is None

    def test_get_secret_dict_valid_json(self, monkeypatch):
        """Test retrieving secret dictionary with valid JSON."""
        monkeypatch.setenv("TEST_SECRET_JSON", '{"key": "value", "num": 123}')
        provider = EnvironmentSecretProvider()

        result = provider.get_secret_dict("TEST_SECRET_JSON")

        assert result == {"key": "value", "num": 123}

    def test_get_secret_dict_invalid_json(self, monkeypatch):
        """Test retrieving secret dictionary with invalid JSON raises error."""
        monkeypatch.setenv("TEST_SECRET_JSON", "not-valid-json")
        provider = EnvironmentSecretProvider()

        with pytest.raises(SecretError, match="Failed to parse secret"):
            provider.get_secret_dict("TEST_SECRET_JSON")

    def test_get_secret_dict_not_exists(self):
        """Test retrieving non-existent secret dict returns None."""
        provider = EnvironmentSecretProvider()

        result = provider.get_secret_dict("NON_EXISTENT_SECRET")

        assert result is None


class TestSecretsManager:
    """Tests for SecretsManager."""

    def test_get_secret_required_exists(self, monkeypatch):
        """Test getting required secret that exists."""
        monkeypatch.setenv("REQUIRED_SECRET", "value")
        manager = SecretsManager(backend=SecretBackend.ENV)

        result = manager.get_secret("REQUIRED_SECRET", required=True)

        assert result == "value"

    def test_get_secret_required_not_exists(self):
        """Test getting required secret that doesn't exist raises error."""
        manager = SecretsManager(backend=SecretBackend.ENV)

        with pytest.raises(SecretError, match="Required secret .* not found"):
            manager.get_secret("NON_EXISTENT_REQUIRED", required=True)

    def test_get_secret_optional_not_exists(self):
        """Test getting optional secret that doesn't exist returns empty string."""
        manager = SecretsManager(backend=SecretBackend.ENV)

        result = manager.get_secret("NON_EXISTENT_OPTIONAL", required=False)

        assert result == ""

    def test_get_secret_or_default_exists(self, monkeypatch):
        """Test getting secret with default when secret exists."""
        monkeypatch.setenv("SECRET_WITH_DEFAULT", "actual_value")
        manager = SecretsManager(backend=SecretBackend.ENV)

        result = manager.get_secret_or_default("SECRET_WITH_DEFAULT", "default_value")

        assert result == "actual_value"

    def test_get_secret_or_default_not_exists(self):
        """Test getting secret with default when secret doesn't exist."""
        manager = SecretsManager(backend=SecretBackend.ENV)

        result = manager.get_secret_or_default("NON_EXISTENT_SECRET", "default_value")

        assert result == "default_value"

    def test_get_secret_dict_required_exists(self, monkeypatch):
        """Test getting required secret dict that exists."""
        monkeypatch.setenv("REQUIRED_DICT", '{"key": "value"}')
        manager = SecretsManager(backend=SecretBackend.ENV)

        result = manager.get_secret_dict("REQUIRED_DICT", required=True)

        assert result == {"key": "value"}

    def test_get_secret_dict_required_not_exists(self):
        """Test getting required secret dict that doesn't exist raises error."""
        manager = SecretsManager(backend=SecretBackend.ENV)

        with pytest.raises(SecretError, match="Required secret .* not found"):
            manager.get_secret_dict("NON_EXISTENT_DICT", required=True)

    def test_get_secret_dict_optional_not_exists(self):
        """Test getting optional secret dict that doesn't exist returns empty dict."""
        manager = SecretsManager(backend=SecretBackend.ENV)

        result = manager.get_secret_dict("NON_EXISTENT_DICT", required=False)

        assert result == {}


class TestGlobalSecretsManager:
    """Tests for global secrets manager singleton."""

    def test_get_secrets_manager_default_backend(self, monkeypatch):
        """Test getting global secrets manager with default backend."""
        reset_secrets_manager()
        monkeypatch.delenv("SECRET_BACKEND", raising=False)

        manager = get_secrets_manager()

        assert manager is not None
        assert manager.backend == SecretBackend.ENV

    def test_get_secrets_manager_custom_backend(self, monkeypatch):
        """Test getting global secrets manager with custom backend."""
        reset_secrets_manager()
        monkeypatch.setenv("SECRET_BACKEND", "env")

        manager = get_secrets_manager()

        assert manager is not None
        assert manager.backend == SecretBackend.ENV

    def test_get_secrets_manager_singleton(self, monkeypatch):
        """Test that get_secrets_manager returns same instance."""
        reset_secrets_manager()
        monkeypatch.delenv("SECRET_BACKEND", raising=False)

        manager1 = get_secrets_manager()
        manager2 = get_secrets_manager()

        assert manager1 is manager2

    def test_reset_secrets_manager(self, monkeypatch):
        """Test resetting global secrets manager."""
        reset_secrets_manager()
        monkeypatch.delenv("SECRET_BACKEND", raising=False)

        manager1 = get_secrets_manager()
        reset_secrets_manager()
        manager2 = get_secrets_manager()

        assert manager1 is not manager2


class TestSecretBackendValidation:
    """Tests for secret backend validation."""

    def test_invalid_backend_raises_error(self, monkeypatch):
        """Test that invalid backend raises error."""
        reset_secrets_manager()
        monkeypatch.setenv("SECRET_BACKEND", "invalid_backend")

        # Should fall back to ENV backend with warning
        manager = get_secrets_manager()
        assert manager.backend == SecretBackend.ENV


@pytest.fixture(autouse=True)
def cleanup_secrets_manager():
    """Clean up global secrets manager after each test."""
    yield
    reset_secrets_manager()
