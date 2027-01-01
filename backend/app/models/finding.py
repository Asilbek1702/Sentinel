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


class Finding(Base):
    __tablename__ = "findings"

    __table_args__ = (
        CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low', 'info')",
            name="check_finding_severity",
        ),
        CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name="check_finding_confidence",
        ),
        CheckConstraint(
            "line_number IS NULL OR line_number > 0",
            name="check_finding_line_number",
        ),
        UniqueConstraint(
            "scan_id",
            "fingerprint",
            name="uq_findings_scan_fingerprint",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    scan_id = Column(
        Integer,
        ForeignKey("scans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    scan = relationship(
        "Scan",
        back_populates="findings",
    )

    @property
    def repository_id(self) -> int:
        return self.scan.repository_id

    @property
    def repository_name(self) -> str:
        return self.scan.repository_name

    tool = Column(
        String(50),
        nullable=False,
    )

    rule_id = Column(
        String(255),
        nullable=False,
    )

    title = Column(
        String(500),
        nullable=False,
    )

    description = Column(
        Text,
        nullable=True,
    )

    severity = Column(
        String(20),
        nullable=False,
    )

    confidence = Column(
        String(20),
        nullable=False,
    )

    file_path = Column(
        String(1000),
        nullable=True,
    )

    line_number = Column(
        Integer,
        nullable=True,
    )

    code_snippet = Column(
        Text,
        nullable=True,
    )

    cwe = Column(
        String(50),
        nullable=True,
    )

    recommendation = Column(
        Text,
        nullable=True,
    )

    fingerprint = Column(
        String(64),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
