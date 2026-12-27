"""Legacy ``magic_links`` table mapping used by ``adapters.database.auth_repositories``."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.database.models import Base


class MagicLinkModel(Base):
    """SQLAlchemy model for magic links (``magic_links`` table)."""

    __tablename__ = "magic_links"

    token_hash: Mapped[str] = mapped_column(String(255), primary_key=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
