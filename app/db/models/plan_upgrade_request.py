from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.timeutils import utcnow
from app.db.base import Base

# pending -> approved (subscription switched to requested_plan) or
# rejected. Terminal once decided - a user who changes their mind submits
# a new request rather than editing this one, keeping the review trail intact.
UPGRADE_REQUEST_STATUSES = ("pending", "approved", "rejected")


class PlanUpgradeRequest(Base):
    __tablename__ = "plan_upgrade_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True)
    requested_plan_id: Mapped[int] = mapped_column(Integer, ForeignKey("subscription_plans.id"))
    note: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

    requested_plan = relationship("SubscriptionPlan", foreign_keys=[requested_plan_id], lazy="joined")
    user = relationship("User", foreign_keys=[user_id], lazy="joined")
