
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ScanStatus = Literal[
    "queued",
    "running",
    "completed",
    "failed",
    "cancelled",
]

ScanType = Literal[
    "full",
    "sast",
    "secrets",
    "dependencies",
]


class ScanCreate(BaseModel):
    scan_type: ScanType = "full"

    branch: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )

    commit_hash: str | None = Field(
        default=None,
        min_length=7,
        max_length=40,
        pattern=r"^[0-9a-fA-F]+$",
    )


class ScanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    repository_name: str
    celery_task_id: str | None

    status: ScanStatus
    scan_type: ScanType

    branch: str
    commit_hash: str | None

    started_at: datetime | None
    finished_at: datetime | None

    error_message: str | None
    warning_message: str | None

    created_at: datetime
    updated_at: datetime


class ScanListResponse(BaseModel):
    items: list[ScanResponse]
    total: int
    skip: int
    limit: int
