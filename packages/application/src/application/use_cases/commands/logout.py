"""Use case for logging out and revoking a session."""

from datetime import datetime

from domain.entities.auth import SessionId
from domain.errors.auth_errors import SessionNotFoundError
from domain.events.auth import SessionRevoked
from domain.repositories.auth_repository import SessionRepository as AuthSessionRepository
from eventing.interfaces import OutboxRepository
from eventing.types import EventEnvelope, EventMetadata
from observability.correlation import CorrelationContext


class LogoutUseCase:
    """
    Use case for logging out a user.

    Business rules:
    - Revoke the current session
    - Session cannot be used after logout
    """

    def __init__(
        self,
        session_repository: AuthSessionRepository,
        outbox_repository: OutboxRepository | None = None,
    ) -> None:
        """
        Initialize use case with dependencies.

        Args:
            session_repository: Repository for sessions
            outbox_repository: Outbox repository for event publishing
        """
        self._session_repo = session_repository
        self._outbox_repo = outbox_repository

    async def execute(self, session_id: str) -> None:
        """
        Execute the logout use case.

        Args:
            session_id: Session identifier to logout

        Raises:
            SessionNotFoundError: If session doesn't exist
        """
        session_id_obj = SessionId(value=session_id)
        session = await self._session_repo.find_by_id(session_id_obj)

        if not session:
            raise SessionNotFoundError(session_id)

        now = datetime.utcnow()
        session.revoke(now)

        await self._session_repo.save(session)

        # Emit session revoked event
        if self._outbox_repo:
            event = SessionRevoked.create(
                session_id=session.id.value,
                user_id=str(session.user_id.value),
                reason="user_logout",
                revoked_by=str(session.user_id.value),
            )
            await self._outbox_repo.save(self._wrap_event(event))

    def _wrap_event(self, domain_event) -> EventEnvelope:
        """Wrap domain event in event envelope for outbox with correlation context."""
        context = CorrelationContext.current()
        metadata = EventMetadata(
            correlation_id=context.correlation_id
            or domain_event.payload.get("correlation_id", domain_event.event_id),
            causation_id=context.causation_id,
            timestamp=domain_event.timestamp,
            user_id=domain_event.payload.get("user_id"),
            source=domain_event.payload.get("source", "backend-api"),
        )
        return EventEnvelope(
            event_id=domain_event.event_id,
            event_type=domain_event.event_type,
            aggregate_id=domain_event.aggregate_id,
            payload=domain_event.payload,
            metadata=metadata,
        )
