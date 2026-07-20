from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutils import utcnow
from app.db.base import Base

# Kept in sync with PROFESSIONS in app/schemas/inquiry.py and the
# dropdown in the public Download page.
PLATFORMS = ("windows", "macos", "linux")


class Inquiry(Base):
    """A lead captured on the public Download page before a client
    installer link is handed out - see app/api/v1/inquiries.py."""

    __tablename__ = "inquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), index=True)
    phone: Mapped[str] = mapped_column(String(32))
    profession: Mapped[str] = mapped_column(String(64))
    platform: Mapped[str] = mapped_column(String(16))
    ip: Mapped[str] = mapped_column(String(64), default="")
