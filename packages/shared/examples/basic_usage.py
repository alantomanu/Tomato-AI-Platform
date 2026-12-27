"""
Example usage of the shared package primitives.

Demonstrates identifiers, value objects, and Result composition for
tenant-scoped identity flows (no curriculum concepts).
"""

from dataclasses import dataclass

from shared import (
    ApplicationError,
    DomainError,
    Failure,
    Identifier,
    InfrastructureError,
    Result,
    Success,
    ValueObject,
)
from shared.typing import JSONDict


@dataclass(frozen=True)
class PlatformUserId(Identifier):
    """Unique identifier for a tenant member."""

    value: str


@dataclass(frozen=True)
class TenantId(Identifier):
    """Unique identifier for a tenant (organization)."""

    value: str


@dataclass(frozen=True)
class EmailAddress(ValueObject):
    """Email address value object with validation."""

    value: str

    def __post_init__(self) -> None:
        if "@" not in self.value or "." not in self.value.split("@")[1]:
            raise DomainError(f"Invalid email address format: {self.value}")


def parse_email(raw_email: str) -> Result[EmailAddress, DomainError]:
    try:
        email = EmailAddress(value=raw_email.strip().lower())
        return Success(email)
    except DomainError as e:
        return Failure(e)


class PlatformUserNotFoundError(ApplicationError):
    """Raised when a tenant member cannot be found."""

    def __init__(self, platform_user_id: PlatformUserId) -> None:
        super().__init__(
            message=f"PlatformUser not found: {platform_user_id}",
            code="PLATFORM_USER_NOT_FOUND",
            platform_user_id=str(platform_user_id),
        )


class DatabaseConnectionError(InfrastructureError):
    """Raised when database connection fails."""

    def __init__(self, database: str, reason: str) -> None:
        super().__init__(
            message=f"Failed to connect to database '{database}': {reason}",
            code="DB_CONNECTION_FAILED",
            database=database,
            reason=reason,
        )


def bind_member_to_tenant(
    platform_user_id: PlatformUserId, tenant_id: TenantId, email: str
) -> Result[JSONDict, ApplicationError]:
    """Simulate binding a verified email to a tenant (composition of Results)."""
    email_result = parse_email(email)
    if email_result.is_failure():
        return Failure(
            ApplicationError(
                f"Invalid email for platform_user {platform_user_id}",
                code="INVALID_EMAIL",
            )
        )
    validated = email_result.unwrap()
    payload: JSONDict = {
        "platform_user_id": str(platform_user_id),
        "tenant_id": str(tenant_id),
        "email": validated.value,
        "status": "active",
    }
    return Success(payload)


if __name__ == "__main__":
    platform_user_id = PlatformUserId(value="fac_12345")
    tenant_id = TenantId(value="tenant_67890")
    print(f"PlatformUser ID: {platform_user_id}")
    print(f"Tenant ID: {tenant_id}")

    email = EmailAddress(value="operator@example.com")
    print(f"Email: {email.value}")

    email_result = parse_email("john.doe@example.com")
    if email_result.is_success():
        print(f"Parsed email: {email_result.unwrap().value}")

    invalid_email_result = parse_email("not-an-email")
    if invalid_email_result.is_failure():
        print(f"Email parsing failed: {invalid_email_result.error}")

    bind_result = bind_member_to_tenant(platform_user_id, tenant_id, "professor@example.com")
    if bind_result.is_success():
        print(f"Bind successful: {bind_result.unwrap()}")

    print("\n✓ All examples completed successfully!")
