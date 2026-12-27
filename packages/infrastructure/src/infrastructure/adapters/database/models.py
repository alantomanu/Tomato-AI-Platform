"""Backward-compatible re-exports (prefer ``infrastructure.database``)."""

from infrastructure.database import Base
from infrastructure.database.legacy_auth_models import MagicLinkModel
from infrastructure.database.outbox_models import EventOutboxModel, IdempotencyTrackingModel

__all__ = ["Base", "EventOutboxModel", "IdempotencyTrackingModel", "MagicLinkModel"]
