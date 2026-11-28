from __future__ import annotations

from pydantic import BaseModel, Field


class JobRef(BaseModel):
    title: str = ""
    company: str = ""
    link: str = ""


class AIAnswerRequest(BaseModel):
    # Bounds keep one request from forwarding an arbitrarily large
    # prompt to the paid AI provider (cost) - far above real use: a
    # screening question is a sentence, the profile summary ~1-2 KB.
    question: str = Field(max_length=4000)
    question_key: str = Field(default="", max_length=4000)  # normalized client-side; server re-normalizes anyway
    options: list[str] | None = Field(default=None, max_length=200)
    input_type: str = Field(default="text", max_length=32)
    positivity: str = Field(default="balanced", max_length=32)
    profile_context: str = Field(default="", max_length=20_000)
    run_id: str | None = None
    job: JobRef | None = None


class AnswerUpsertRequest(BaseModel):
    question_key: str
    answer_value: str
    source: str = "manual"
    options_snapshot: list[str] | None = None


class AnswerDeleteRequest(BaseModel):
    question_key: str


class BulkAnswerItem(BaseModel):
    question_key: str
    answer_value: str


class BulkAnswerRequest(BaseModel):
    answers: list[BulkAnswerItem] = Field(default_factory=list)
