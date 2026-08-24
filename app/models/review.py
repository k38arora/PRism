"""Review-run schemas: what was reviewed, under which context configuration,
what it produced, and what it cost.

`ContextStrategy` exists on day one because the whole point of the project
(plan sections 4 and 8) is measuring whether richer context actually improves
review quality. If the strategy is not recorded on every run, the experiment
cannot be reconstructed later.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.models.finding import Finding, VerifiedFinding
from app.models.ticket import ExtractedRequirements, TicketContext


class ContextStrategy(StrEnum):
    """The retrieval configurations compared in the plan's experiments."""

    DIFF_ONLY = "diff_only"
    DIFF_PLUS_CHANGED_FILES = "diff_plus_changed_files"
    DIFF_PLUS_STATIC = "diff_plus_static"
    DIFF_PLUS_STATIC_SEMANTIC = "diff_plus_static_semantic"


class ReviewConfig(BaseModel):
    """Everything that could change the result. Two runs with equal configs
    should be comparable; two runs with different configs never are."""

    model_config = ConfigDict(extra="forbid")

    context_strategy: ContextStrategy = ContextStrategy.DIFF_ONLY
    use_ticket: bool = Field(
        default=True, description="Experiment A/B/C toggle: withhold the ticket entirely."
    )
    verifier_enabled: bool = True
    reviewer_model: str = "claude-sonnet-5"
    extractor_model: str = "claude-haiku-4-5-20251001"
    verifier_model: str = "claude-sonnet-5"
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    min_confidence_to_surface: float = Field(default=0.7, ge=0.0, le=1.0)

    @property
    def label(self) -> str:
        """Short human label used in experiment tables."""
        ticket = "+ticket" if self.use_ticket else "-ticket"
        verifier = "+verifier" if self.verifier_enabled else "-verifier"
        return f"{self.context_strategy}/{ticket}/{verifier}"


class ContextFile(BaseModel):
    """One file handed to the reviewer as context.

    `reason` is not decoration — deterministic retrieval has to be able to
    explain why each file was pulled in, and it becomes the debugging trail
    when retrieval pulls the wrong thing.
    """

    model_config = ConfigDict(extra="forbid")

    path: str
    content: str
    reason: str = Field(description="e.g. 'changed file', 'imported by processPayment.ts'")
    truncated: bool = False


class ReviewInput(BaseModel):
    """The fully assembled input to the Review Engine."""

    model_config = ConfigDict(extra="forbid")

    diff: str
    pr_title: str = ""
    pr_description: str = ""
    ticket: TicketContext | None = None
    requirements: ExtractedRequirements | None = None
    context_files: list[ContextFile] = Field(default_factory=list)


class Usage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cost_usd=round(self.cost_usd + other.cost_usd, 6),
        )


class ReviewRun(BaseModel):
    """One complete review of one target under one config."""

    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    target: str = Field(description="Eval case id, or 'workspace/repo#17@abc123' for a real PR.")
    commit: str | None = None
    config: ReviewConfig = Field(default_factory=ReviewConfig)
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    duration_seconds: float = 0.0
    usage: Usage = Field(default_factory=Usage)

    raw_findings: list[Finding] = Field(
        default_factory=list, description="Everything the reviewer proposed, pre-verification."
    )
    verified: list[VerifiedFinding] = Field(default_factory=list)
    error: str | None = None

    @property
    def surfaced_findings(self) -> list[Finding]:
        """What a developer would actually see."""
        if not self.config.verifier_enabled:
            return [
                f for f in self.raw_findings
                if f.confidence >= self.config.min_confidence_to_surface
            ]
        return [
            v.finding
            for v in self.verified
            if v.surfaced and v.final_confidence >= self.config.min_confidence_to_surface
        ]

    @property
    def suppressed_findings(self) -> list[Finding]:
        return [f for f in self.raw_findings if f not in self.surfaced_findings]

    @property
    def abstained(self) -> bool:
        """The reviewer said 'no high-confidence issues found'."""
        return not self.surfaced_findings
