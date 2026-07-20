from __future__ import annotations

from pydantic import BaseModel, Field


class PlanUpgradeRequestCreate(BaseModel):
    plan_id: int
    note: str = Field(default="", max_length=500)
