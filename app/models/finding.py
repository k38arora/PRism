"""Finding schemas — the output contract of the reviewer.

Section 6 of the plan is the rule here: every finding must answer what is
wrong, where, why, on what evidence, against which requirement, and how
confident the system is. The schema enforces that structurally so a vague
comment cannot physically be represented.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_REF_PATTERN = re.compile(r"^(?P<file>.+?):(?P<line>\d+)$")


class Category(StrEnum):
    REQUIREMENT_MISMATCH = "requirement_mismatch"
    CORRECTNESS = "correctness"
    MISSING_EDGE_CASE = "missing_edge_case"
    MISSING_VALIDATION = "missing_validation"
    SECURITY = "security"
    PERFORMANCE = "performance"


class Severity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CodeLocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str
    line: int = Field(ge=1, description="1-indexed line in the post-change file.")
    end_line: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        if self.end_line is not None and self.end_line < self.line:
            raise ValueError("end_line must be >= line")
        return self

    def __str__(self) -> str:
        return f"{self.file}:{self.line}" if self.end_line is None else (
            f"{self.file}:{self.line}-{self.end_line}"
        )


class EvidenceRef(BaseModel):
    """A citation into real code.

    Accepts the plan's compact `"payment.ts:81"` form and normalizes it, so
    the model can emit strings while the rest of the system gets structure it
    can verify (the file exists, the line exists, the quote matches).
    """

    model_config = ConfigDict(extra="forbid")

    file: str
    line: int = Field(ge=1)
    quote: str | None = Field(
        default=None, description="Verbatim source line, used to detect hallucinated citations."
    )

    @model_validator(mode="before")
    @classmethod
    def _accept_compact_string(cls, value: Any) -> Any:
        if isinstance(value, str):
            match = _REF_PATTERN.match(value.strip())
            if not match:
                raise ValueError(f"Evidence string must be 'file:line', got {value!r}")
            return {"file": match["file"], "line": int(match["line"])}
        return value

    def __str__(self) -> str:
        return f"{self.file}:{self.line}"


class Finding(BaseModel):
    """A single reviewer finding. Validated before it can reach Bitbucket."""

    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(default=None, description="Assigned by the pipeline, not the model.")
    category: Category
    severity: Severity
    location: CodeLocation
    # The min_length floors below are the real defence against stub output
    # ("...", "TODO"): a model that has nothing to say cannot satisfy them.
    title: str = Field(min_length=8, max_length=120)
    explanation: str = Field(
        min_length=40,
        description="Why this is wrong, in terms of concrete program behavior.",
    )
    failure_scenario: str | None = Field(
        default=None,
        description="Concrete inputs or state that trigger the bug. Required for correctness "
        "and edge-case findings by `_require_failure_scenario`.",
    )
    evidence: list[EvidenceRef] = Field(
        min_length=1, description="At least one citation. A finding with no evidence is a guess."
    )
    requirement_refs: list[str] = Field(
        default_factory=list,
        description="e.g. ['PAY-142 AC-2']. Required for requirement_mismatch findings.",
    )
    suggestion: str = Field(min_length=10)
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("title", "explanation", "suggestion")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _requirement_mismatch_must_cite_requirement(self) -> Self:
        if self.category is Category.REQUIREMENT_MISMATCH and not self.requirement_refs:
            raise ValueError(
                "A requirement_mismatch finding must cite at least one requirement_ref"
            )
        return self

    @model_validator(mode="after")
    def _require_failure_scenario(self) -> Self:
        needs_scenario = {Category.CORRECTNESS, Category.MISSING_EDGE_CASE}
        if self.category in needs_scenario and not self.failure_scenario:
            raise ValueError(f"A {self.category} finding must describe a concrete failure_scenario")
        return self


class VerificationResult(BaseModel):
    """Output of the Finding Verifier. It does not find new issues; it judges
    whether the evidence supports the one it was given."""

    model_config = ConfigDict(extra="forbid")

    supported: bool
    reason: str = Field(min_length=10)
    confidence: float = Field(ge=0.0, le=1.0)
    corrected_severity: Severity | None = Field(
        default=None, description="Set when the finding is real but over- or under-stated."
    )


class VerifiedFinding(BaseModel):
    """A finding paired with its verdict. Suppressed findings are kept, not
    deleted, because the abstention/false-positive metrics need them."""

    model_config = ConfigDict(extra="forbid")

    finding: Finding
    verification: VerificationResult

    @property
    def surfaced(self) -> bool:
        return self.verification.supported

    @property
    def final_confidence(self) -> float:
        """Joint confidence: the reviewer's belief tempered by the verifier's."""
        return round(self.finding.confidence * self.verification.confidence, 4)
