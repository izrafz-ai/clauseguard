"""Pydantic v2 API schemas for ClauseGuard."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

ProcessingMode = Literal["local_only", "redacted_cloud", "direct_cloud"]


class PlaybookRule(BaseModel):
    clause_key: str
    label: str
    rule_type: Literal["max_number", "min_number", "require_true"]
    threshold: Optional[float] = None
    warn_threshold: Optional[float] = None
    severity_on_fail: Literal["BLOCKER", "WARN"] = "WARN"
    redline_template: str = ""


class PlaybookPayload(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = ""
    jurisdiction: str = "Global / Malaysia"
    rules: list[PlaybookRule] = Field(min_length=1)


class PlaybookOut(BaseModel):
    id: str
    name: str
    description: str
    jurisdiction: str
    rules: list[dict]
    is_builtin: bool
    created_at: datetime
    updated_at: datetime
