from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


class Scan(Base):
    __tablename__ = "scans"

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
            name="check_scan_status",
        ),
        CheckConstraint(
            "scan_type IN ('full', 'sast', 'secrets', 'dependencies')",
            name="check_scan_type",
        ),
        UniqueConstraint(
            "celery_task_id",
            name="uq_scans_celery_task_id",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    celery_task_id = Column(
        String(255),
        nullable=True,
    )

    repository_id = Column(
        Integer,
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    repository = relationship(
        "Repository",
        back_populates="scans",
    )

    @property
    def repository_name(self) -> str:
        return self.repository.full_name

    findings = relationship(
        "Finding",
        back_populates="scan",
        cascade="all, delete-orphan",
    )

    status = Column(
        String(20),
        nullable=False,
        default="queued",
        server_default="queued",
    )

    scan_type = Column(
        String(30),
        nullable=False,
        default="full",
        server_default="full",
    )

    branch = Column(
        String(255),
        nullable=False,
    )

    commit_hash = Column(
        String(40),
        nullable=True,
    )

    started_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    finished_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_message = Column(
        Text,
        nullable=True,
    )

    # What a finished scan did not cover; null when nothing was left out.
    warning_message = Column(
        Text,
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
