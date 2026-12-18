
from datetime import datetime
from typing import Literal

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class RepositoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    full_name: str = Field(min_length=1, max_length=200)

    description: str | None = None

    language: str | None = None
    language_color: str | None = None

    default_branch: str = "main"

    visibility: Literal["private", "public"] = "private"
    status: Literal["connected", "disconnected"] = "connected"

    stars: int = Field(default=0, ge=0)

    url: AnyHttpUrl | None = None


class RepositoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    full_name: str | None = Field(default=None, min_length=1, max_length=200)

    description: str | None = None

    language: str | None = None
    language_color: str | None = None

    default_branch: str | None = None

    visibility: Literal["private", "public"] | None = None
    status: Literal["connected", "disconnected"] | None = None

    stars: int | None = Field(default=None, ge=0)

    url: AnyHttpUrl | None = None

    @model_validator(mode="after")
    def validate_non_nullable_fields(self):
        non_nullable_fields = {
            "name",
            "full_name",
            "default_branch",
            "visibility",
            "status",
            "stars",
        }

        for field_name in non_nullable_fields:
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(
                    f"Field '{field_name}' cannot be null"
                )

        return self


class RepositoryResponse(BaseModel):
    id: int

    name: str
    full_name: str

    description: str | None

    language: str | None
    language_color: str | None

    default_branch: str

    visibility: str
    status: str

    stars: int

    url: str | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
