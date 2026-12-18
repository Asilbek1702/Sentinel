
from datetime import datetime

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


class Repository(Base):
    __tablename__ = "repositories"

    __table_args__ = (
        CheckConstraint(
            "visibility IN ('private', 'public')",
            name="check_repository_visibility",
        ),
        CheckConstraint(
            "status IN ('connected', 'disconnected')",
            name="check_repository_status",
        ),
        UniqueConstraint(
            "user_id",
            "full_name",
            name="uq_repositories_user_full_name",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user = relationship("User", back_populates="repositories")

    scans = relationship(
        "Scan",
        back_populates="repository",
        cascade="all, delete-orphan",
    )

    name = Column(String(100), nullable=False)
    full_name = Column(String(200), nullable=False, index=True)

    description = Column(Text, nullable=True)

    language = Column(String(50), nullable=True)
    language_color = Column(String(20), nullable=True)

    default_branch = Column(String(100), nullable=False, default="main")

    visibility = Column(String(20), nullable=False, default="private")
    status = Column(String(20), nullable=False, default="connected")

    stars = Column(Integer, nullable=False, default=0)

    url = Column(String(500), nullable=True)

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
