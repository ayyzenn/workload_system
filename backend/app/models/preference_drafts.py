"""Saved Preference board snapshots (restore-safe drafts)."""

from __future__ import annotations

from typing import Any, TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.reference import Term


class PreferenceDraft(TimestampMixin, Base):
    """Named snapshot of Pref 1–2 / row fields for one term."""

    __tablename__ = "preference_drafts"
    __table_args__ = (
        UniqueConstraint("term_id", "name", name="uq_preference_drafts_term_name"),
        Index("ix_preference_drafts_term_id", "term_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    term_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("terms.id", onupdate="CASCADE", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    term: Mapped[Term] = relationship()
