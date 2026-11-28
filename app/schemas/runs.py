from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field


def _truncate(limit: int):
    """Clip over-long strings to the DB column width instead of
    rejecting them. These come from scraped job pages the user doesn't
    control, and the client's outbox drops any rejected report - a 422
    here would silently lose a real application record, while an
    untrimmed value is a DB error (500) on PostgreSQL."""

    def clip(value):
        return value[:limit] if isinstance(value, str) else value

    return BeforeValidator(clip)


Str32 = Annotated[str, _truncate(32)]
Str255 = Annotated[str, _truncate(255)]
Text20k = Annotated[str, _truncate(20_000)]


class RunStartRequest(BaseModel):
    device_name: Str255 = ""
    keywords: Text20k = ""
    local_cap: int | None = None


class RunFinishRequest(BaseModel):
    applied: int = Field(default=0, ge=0)
    skipped: int = Field(default=0, ge=0)
    failed: int = Field(default=0, ge=0)


class ApplicationReport(BaseModel):
    # Idempotency key - must fit its String(36) column exactly; a client
    # generating anything longer is a bug worth surfacing, not clipping.
    client_event_id: str = Field(min_length=1, max_length=36)
    run_id: str | None = Field(default=None, max_length=36)
    company: Str255 = ""
    title: Str255 = ""
    location: Str255 = ""
    salary: Str255 = ""
    job_link: Text20k = ""
    status: str = Field(default="applied", max_length=32)  # applied | failed | skipped | already_applied
    resume_used: Str255 = ""
    notes: Text20k = ""
    client_reported_at: str | None = Field(default=None, max_length=64)


class TelemetryLogEntry(BaseModel):
    ts: str = ""
    level: str = "INFO"
    logger: str = ""
    message: str = ""


class TelemetryLogsRequest(BaseModel):
    # The endpoint already stores at most 500; cap what gets parsed too.
    entries: list[TelemetryLogEntry] = Field(default_factory=list, max_length=500)
