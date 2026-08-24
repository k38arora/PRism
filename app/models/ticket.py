"""Ticket-side schemas: the normalized ticket and the structured requirements
extracted from it (Stage A of the reviewer).

Nothing downstream of `TicketContext` should know or care whether the ticket
came from Jira, Linear, or a markdown file on disk.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class RequirementType(StrEnum):
    FUNCTIONAL = "functional"
    SECURITY = "security"
    PERFORMANCE = "performance"
    DATA = "data"
    UX = "ux"


class Requirement(BaseModel):
    """One atomic, checkable requirement extracted from a ticket.

    "Atomic" matters: `AC-1: token expires after 30 minutes and can only be
    used once` is two requirements, and splitting them is what lets the
    reviewer report which half was violated.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Stable id within the ticket, e.g. 'AC-1'.")
    requirement: str = Field(
        description="A single checkable statement, phrased as an assertion about the system."
    )
    type: RequirementType = RequirementType.FUNCTIONAL
    source: str | None = Field(
        default=None,
        description="Verbatim ticket text this was derived from, so extraction can be audited.",
    )

    @property
    def ref(self) -> str:
        return self.id


class TicketContext(BaseModel):
    """Provider-agnostic ticket. This is the boundary type."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(description="Ticket key, e.g. 'PAY-142'.")
    title: str
    description: str = ""
    acceptance_criteria: list[str] = Field(default_factory=list)
    relevant_comments: list[str] = Field(default_factory=list)

    def qualified_ref(self, requirement_id: str) -> str:
        """'PAY-142 AC-2' — the citation format used in findings."""
        return f"{self.key} {requirement_id}"


class ExtractedRequirements(BaseModel):
    """Output of Stage A."""

    model_config = ConfigDict(extra="forbid")

    ticket_key: str
    requirements: list[Requirement] = Field(default_factory=list)

    def by_id(self, requirement_id: str) -> Requirement | None:
        return next((r for r in self.requirements if r.id == requirement_id), None)
