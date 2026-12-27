"""Secure secrets management with support for multiple backends."""

from __future__ import annotations

import json
import logging
import os
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class SecretBackend(str, Enum):
    """Supported secret backend types."""

    ENV = "env"  # Environment variables (default, dev)
    AWS_SECRETS_MANAGER = "aws_secrets_manager"  # AWS Secrets Manager
    VAULT = "vault"  # HashiCorp Vault
    GCP_SECRET_MANAGER = "gcp_secret_manager"  # Google Cloud Secret Manager
    AZURE_KEY_VAULT = "azure_key_vault"  # Azure Key Vault
    K8S_SECRETS = "k8s_secrets"  # Kubernetes Secrets


class SecretError(RuntimeError):
    """Raised when secret retrieval fails."""


class SecretProvider(ABC):
    """Abstract base class for secret providers."""

    @abstractmethod
    def get_secret(self, key: str) -> str | None:
        """
        Retrieve a secret by key.

        Args:
            key: Secret key/name

        Returns:
            Secret value or None if not found

        Raises:
            SecretError: If secret retrieval fails
        """

    @abstractmethod
    def get_secret_dict(self, key: str) -> dict[str, Any] | None:
        """
        Retrieve a secret dictionary (for structured secrets).

        Args:
            key: Secret key/name

        Returns:
            Secret dictionary or None if not found

        Raises:
            SecretError: If secret retrieval fails
        """


class EnvironmentSecretProvider(SecretProvider):
    """Secret provider that reads from environment variables."""

    def get_secret(self, key: str) -> str | None:
        """Get secret from environment variable."""
        value = os.environ.get(key)
        if value:
            logger.debug(f"Secret '{key}' retrieved from environment")
        return value

    def get_secret_dict(self, key: str) -> dict[str, Any] | None:
        """Get secret dictionary from environment variable (JSON-encoded)."""
        value = self.get_secret(key)
        if not value:
            return None

        try:
            return json.loads(value)
        except json.JSONDecodeError as e:
            raise SecretError(
                f"Failed to parse secret '{key}' as JSON: {e}"
            ) from e


class AWSSecretsManagerProvider(SecretProvider):
    """Secret provider for AWS Secrets Manager."""

    def __init__(self, region_name: str | None = None):
        """
        Initialize AWS Secrets Manager provider.

        Args:
            region_name: AWS region (uses AWS_REGION env var if not provided)
        """
        try:
            import boto3
        except ImportError as e:
            raise SecretError(
                "boto3 is required for AWS Secrets Manager. "
                "Install with: pip install boto3"
            ) from e

        self.region_name = region_name or os.environ.get("AWS_REGION", "us-east-1")
        self.client = boto3.client("secretsmanager", region_name=self.region_name)
        logger.info(
            f"AWS Secrets Manager provider initialized (region: {self.region_name})"
        )

    def get_secret(self, key: str) -> str | None:
        """Get secret from AWS Secrets Manager."""
        try:
            response = self.client.get_secret_value(SecretId=key)
            logger.debug(f"Secret '{key}' retrieved from AWS Secrets Manager")
            return response.get("SecretString")
        except self.client.exceptions.ResourceNotFoundException:
            logger.warning(f"Secret '{key}' not found in AWS Secrets Manager")
            return None
        except Exception as e:
            raise SecretError(
                f"Failed to retrieve secret '{key}' from AWS Secrets Manager: {e}"
            ) from e

    def get_secret_dict(self, key: str) -> dict[str, Any] | None:
        """Get secret dictionary from AWS Secrets Manager."""
        value = self.get_secret(key)
        if not value:
            return None

        try:
            return json.loads(value)
        except json.JSONDecodeError as e:
            raise SecretError(
                f"Failed to parse secret '{key}' as JSON: {e}"
            ) from e


class VaultSecretProvider(SecretProvider):
    """Secret provider for HashiCorp Vault."""

    def __init__(
        self,
        vault_addr: str | None = None,
        vault_token: str | None = None,
        mount_point: str = "secret",
    ):
        """
        Initialize Vault provider.

        Args:
            vault_addr: Vault server address (uses VAULT_ADDR env var if not provided)
            vault_token: Vault token (uses VAULT_TOKEN env var if not provided)
            mount_point: Vault mount point (default: "secret")
        """
        try:
            import hvac
        except ImportError as e:
            raise SecretError(
                "hvac is required for HashiCorp Vault. "
                "Install with: pip install hvac"
            ) from e

        self.vault_addr = vault_addr or os.environ.get("VAULT_ADDR")
        self.vault_token = vault_token or os.environ.get("VAULT_TOKEN")
        self.mount_point = mount_point

        if not self.vault_addr:
            raise SecretError("VAULT_ADDR environment variable or vault_addr parameter is required")
        if not self.vault_token:
            raise SecretError("VAULT_TOKEN environment variable or vault_token parameter is required")

        self.client = hvac.Client(url=self.vault_addr, token=self.vault_token)

        if not self.client.is_authenticated():
            raise SecretError("Failed to authenticate with Vault")

        logger.info(f"Vault provider initialized (addr: {self.vault_addr})")

    def get_secret(self, key: str) -> str | None:
        """Get secret from Vault."""
        try:
            response = self.client.secrets.kv.v2.read_secret_version(
                path=key, mount_point=self.mount_point
            )
            data = response["data"]["data"]
            logger.debug(f"Secret '{key}' retrieved from Vault")

            # If the secret has a single value field, return it directly
            if "value" in data:
                return data["value"]
            # Otherwise, return the first value (for backwards compatibility)
            return list(data.values())[0] if data else None

        except Exception as e:
            logger.warning(f"Secret '{key}' not found in Vault: {e}")
            return None

    def get_secret_dict(self, key: str) -> dict[str, Any] | None:
        """Get secret dictionary from Vault."""
        try:
            response = self.client.secrets.kv.v2.read_secret_version(
                path=key, mount_point=self.mount_point
            )
            logger.debug(f"Secret '{key}' retrieved from Vault")
            return response["data"]["data"]
        except Exception as e:
            logger.warning(f"Secret '{key}' not found in Vault: {e}")
            return None


class GCPSecretManagerProvider(SecretProvider):
    """Secret provider for Google Cloud Secret Manager."""

    def __init__(self, project_id: str | None = None):
        """
        Initialize GCP Secret Manager provider.

        Args:
            project_id: GCP project ID (uses GCP_PROJECT env var if not provided)
        """
        try:
            from google.cloud import secretmanager
        except ImportError as e:
            raise SecretError(
                "google-cloud-secret-manager is required for GCP Secret Manager. "
                "Install with: pip install google-cloud-secret-manager"
            ) from e

        self.project_id = project_id or os.environ.get("GCP_PROJECT")
        if not self.project_id:
            raise SecretError("GCP_PROJECT environment variable or project_id parameter is required")

        self.client = secretmanager.SecretManagerServiceClient()
        logger.info(f"GCP Secret Manager provider initialized (project: {self.project_id})")

    def get_secret(self, key: str) -> str | None:
        """Get secret from GCP Secret Manager."""
        try:
            name = f"projects/{self.project_id}/secrets/{key}/versions/latest"
            response = self.client.access_secret_version(request={"name": name})
            logger.debug(f"Secret '{key}' retrieved from GCP Secret Manager")
            return response.payload.data.decode("UTF-8")
        except Exception as e:
            logger.warning(f"Secret '{key}' not found in GCP Secret Manager: {e}")
            return None

    def get_secret_dict(self, key: str) -> dict[str, Any] | None:
        """Get secret dictionary from GCP Secret Manager."""
        value = self.get_secret(key)
        if not value:
            return None

        try:
            return json.loads(value)
        except json.JSONDecodeError as e:
            raise SecretError(
                f"Failed to parse secret '{key}' as JSON: {e}"
            ) from e


class SecretsManager:
    """
    Centralized secrets manager with multiple backend support.

    Provides a unified interface for retrieving secrets from various backends
    (environment variables, AWS Secrets Manager, HashiCorp Vault, etc.).
    """

    def __init__(
        self,
        backend: SecretBackend = SecretBackend.ENV,
        provider: SecretProvider | None = None,
        **provider_kwargs: Any,
    ):
        """
        Initialize secrets manager.

        Args:
            backend: Secret backend type
            provider: Custom provider instance (overrides backend)
            **provider_kwargs: Additional arguments for provider initialization
        """
        if provider:
            self.provider = provider
        else:
            self.provider = self._create_provider(backend, **provider_kwargs)

        self.backend = backend
        logger.info(f"SecretsManager initialized with backend: {backend}")

    def _create_provider(
        self, backend: SecretBackend, **kwargs: Any
    ) -> SecretProvider:
        """Create provider instance based on backend type."""
        if backend == SecretBackend.ENV:
            return EnvironmentSecretProvider()
        elif backend == SecretBackend.AWS_SECRETS_MANAGER:
            return AWSSecretsManagerProvider(**kwargs)
        elif backend == SecretBackend.VAULT:
            return VaultSecretProvider(**kwargs)
        elif backend == SecretBackend.GCP_SECRET_MANAGER:
            return GCPSecretManagerProvider(**kwargs)
        else:
            raise SecretError(f"Unsupported secret backend: {backend}")

    def get_secret(self, key: str, required: bool = True) -> str:
        """
        Get secret by key.

        Args:
            key: Secret key/name
            required: If True, raises SecretError if secret not found

        Returns:
            Secret value

        Raises:
            SecretError: If secret not found and required=True
        """
        value = self.provider.get_secret(key)

        if value is None and required:
            raise SecretError(
                f"Required secret '{key}' not found in {self.backend}"
            )

        return value or ""

    def get_secret_or_default(self, key: str, default: str) -> str:
        """
        Get secret by key with a default fallback.

        Args:
            key: Secret key/name
            default: Default value if secret not found

        Returns:
            Secret value or default
        """
        value = self.provider.get_secret(key)
        return value if value is not None else default

    def get_secret_dict(self, key: str, required: bool = True) -> dict[str, Any]:
        """
        Get secret dictionary.

        Args:
            key: Secret key/name
            required: If True, raises SecretError if secret not found

        Returns:
            Secret dictionary

        Raises:
            SecretError: If secret not found and required=True
        """
        value = self.provider.get_secret_dict(key)

        if value is None and required:
            raise SecretError(
                f"Required secret '{key}' not found in {self.backend}"
            )

        return value or {}


# Global singleton instance
_secrets_manager: SecretsManager | None = None


def get_secrets_manager() -> SecretsManager:
    """
    Get the global secrets manager instance.

    Returns:
        SecretsManager singleton instance
    """
    global _secrets_manager

    if _secrets_manager is None:
        # Determine backend from environment
        backend_str = os.environ.get("SECRET_BACKEND", "env").lower()
        try:
            backend = SecretBackend(backend_str)
        except ValueError:
            logger.warning(
                f"Invalid SECRET_BACKEND '{backend_str}', falling back to 'env'"
            )
            backend = SecretBackend.ENV

        _secrets_manager = SecretsManager(backend=backend)

    return _secrets_manager


def reset_secrets_manager() -> None:
    """Reset the global secrets manager (for testing)."""
    global _secrets_manager
    _secrets_manager = None
