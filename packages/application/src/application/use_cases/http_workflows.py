"""
HTTP-oriented workflow types exposed to the API presentation layer.

``api.api`` must not import ``application.runtime`` directly (see presentation
compliance tests). Import symbols from this module instead.
"""

from domain.errors.admin_user_management import AdminUserManagementDomainError
from domain.errors.public_invitation import PublicInvitationDomainError
from domain.ports.public_registration import (
    AcceptPublicRegistrationCommand,
    PublicRegistrationPortraitSettings,
)

from application.use_cases.commands.admin_user_management.operations import (
    AdminUserManagementOperationsUseCase,
)
from application.use_cases.commands.public_registration.accept_invitation import (
    AcceptPublicRegistrationInvitationUseCase,
)
from application.use_cases.commands.public_registration.get_invitation_details import (
    GetPublicInvitationDetailsUseCase,
)

AcceptPublicInvitationBody = AcceptPublicRegistrationCommand
PublicInvitationPortraitSettings = PublicRegistrationPortraitSettings

__all__ = [
    "AcceptPublicInvitationBody",
    "AcceptPublicRegistrationInvitationUseCase",
    "AdminUserManagementDomainError",
    "AdminUserManagementOperationsUseCase",
    "GetPublicInvitationDetailsUseCase",
    "PublicInvitationDomainError",
    "PublicInvitationPortraitSettings",
]
