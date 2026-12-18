from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


FindingSeverity = Literal[
    "critical",
    "high",
    "medium",
    "low",
    "info",
]

FindingConfidence = Literal[
    "high",
    "medium",
    "low",
]


class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scan_id: int

    tool: str
    rule_id: str
    title: str
    description: str | None

    severity: FindingSeverity
    confidence: FindingConfidence

    file_path: str | None
    line_number: int | None

    code_snippet: str | None
    cwe: str | None
    recommendation: str | None

    fingerprint: str
    created_at: datetime


class FindingListResponse(BaseModel):
    items: list[FindingResponse]
    total: int
    skip: int
    limit: int