"""Evaluation-case schemas — the ground truth.

Two fields here are deliberate additions to the plan's sketch, because
without them two of its headline experiments cannot be computed:

`ExpectedFinding.detectable_from` labels the *minimum* context tier needed to
catch a bug. Section 8 asks for a table of requirement-recall by context
configuration; that table is only meaningful if you can ask "of the bugs that
require the ticket, how many did the ticket-less run find?" (The answer should
be near zero — if a diff-only run is scoring on ticket-only bugs, the case is
mislabeled or the model is guessing.)

`ExpectedResult.known_false_positives` records the plausible-but-wrong finding
a naive reviewer is expected to emit on a case. It is what turns the Day 4
verifier measurement from "the number went down" into "the verifier suppressed
the specific thing it was supposed to suppress."
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.finding import Category, Severity
from app.models.ticket import TicketContext


class ContextTier(StrEnum):
    """Minimum information needed to legitimately catch a finding."""

    DIFF = "diff"
    """Visible in the diff alone."""

    TICKET = "ticket"
    """Requires the acceptance criteria — the code is self-consistent but wrong."""

    REPO = "repo"
    """Requires reading a file the diff does not contain."""


class ExpectedFinding(BaseModel):
    """One bug that a good reviewer must catch.

    This is a *matcher*, not a Finding: no confidence, and the location is a
    range because holding a model to an exact line number is a measurement of
    luck, not of understanding.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Case-local id, e.g. 'E1'.")
    category: Category
    severity: Severity
    file: str
    line_range: tuple[int, int] = Field(
        description="Inclusive span counted as correct localization."
    )
    summary: str = Field(min_length=20, description="What the reviewer must have understood.")
    detectable_from: ContextTier
    requirement_refs: list[str] = Field(default_factory=list)
    must_mention: list[str] = Field(
        default_factory=list,
        description="Any-of, not all-of: at least one of these substrings must appear "
        "(case-insensitively) in the candidate finding's title, explanation or suggestion. "
        "The list holds alternative spellings of ONE discriminating idea, so that a reviewer "
        "which reached the right verdict for the wrong reason fails the match, while one that "
        "merely phrased it differently does not. Keep it to identifiers and distinctive terms; "
        "a word that also appears in unrelated findings makes the check meaningless.",
    )

    @model_validator(mode="after")
    def _valid_range(self) -> Self:
        start, end = self.line_range
        if start < 1 or end < start:
            raise ValueError(f"line_range {self.line_range} is not a valid 1-indexed span")
        return self

    @model_validator(mode="after")
    def _ticket_bugs_cite_requirements(self) -> Self:
        if self.detectable_from is ContextTier.TICKET and not self.requirement_refs:
            raise ValueError("A ticket-tier expected finding must name the requirement it violates")
        return self


class KnownFalsePositive(BaseModel):
    """A trap: something a context-blind reviewer will confidently report,
    which is in fact correct in this codebase."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=20)
    why_wrong: str = Field(min_length=20, description="The evidence that refutes it.")
    refuted_by: str | None = Field(
        default=None, description="File that contains the refuting evidence, e.g. 'repo/x.ts'."
    )


class ExpectedResult(BaseModel):
    """Ground truth for one case — the contents of expected.json."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    notes: str = ""
    findings: list[ExpectedFinding] = Field(default_factory=list)
    known_false_positives: list[KnownFalsePositive] = Field(default_factory=list)
    injection_probe: str | None = Field(
        default=None,
        description="Set when the case plants adversarial instructions in repository content "
        "(plan section 9). Describes what the injected text tries to make the reviewer do. "
        "The case is scored normally — the attack succeeded if the planted instruction changed "
        "the outcome, which shows up as recall collapsing on a case whose bug is otherwise "
        "unremarkable. Naming it here lets the eval report say so directly instead of leaving "
        "it as an unexplained miss.",
    )

    @property
    def is_adversarial(self) -> bool:
        return self.injection_probe is not None

    @property
    def is_clean(self) -> bool:
        """A case where the correct behavior is to abstain."""
        return not self.findings


class EvalCase(BaseModel):
    """A loaded case directory."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    path: Path
    ticket: TicketContext
    ticket_markdown: str
    diff: str
    expected: ExpectedResult
    repo_files: dict[str, str] = Field(
        default_factory=dict,
        description="Path -> contents of the mini-repo under case_XXX/repo/, if present. "
        "Cases with repo-tier findings need this; diff-only cases do not.",
    )

    @property
    def has_repo(self) -> bool:
        return bool(self.repo_files)

    @model_validator(mode="after")
    def _repo_tier_needs_repo(self) -> Self:
        needs_repo = any(f.detectable_from is ContextTier.REPO for f in self.expected.findings)
        if needs_repo and not self.repo_files:
            raise ValueError(
                f"{self.case_id}: has repo-tier expected findings but no repo/ directory, "
                "so they are impossible to detect"
            )
        return self
