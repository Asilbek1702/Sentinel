from pydantic import BaseModel

from app.schemas.finding import FindingSummary


class DashboardResponse(BaseModel):
    repositories: int
    scans: int
    active_scans: int

    # Current findings: the latest completed scan per repository and tool.
    findings: FindingSummary
