"""Evaluation-case schemas — the ground truth.

The dataset's job is not to contain as many bugs as possible. It is to answer,
with numbers you can trust:

1. Can the reviewer find genuine bugs?
2. Can it check an implementation against ticket requirements?
3. Can repository context surface defects invisible in the diff?
4. Can repository context prove an *apparent* defect is actually safe?
5. Can it avoid false positives?
6. Can it abstain on a clean PR?
7. Can it ignore instructions planted in repository content?
8. Does adding ticket/repo context measurably improve any of the above?

Question 4 is the one that shapes these schemas. A dataset where nearly every
PR is buggy silently rewards a reviewer for the prior "something is probably
wrong here", and a noisy reviewer scores well on it. So clean and hard-negative
cases are first-class, `must_detect` distinguishes required findings from
tolerated ones, and abstention is a measured outcome rather than the absence of
one.
"""

from __future__ import annotations

import re
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.finding import Category, Severity
from app.models.ticket import TicketContext

_FINDING_ID = re.compile(r"^[A-Z][A-Z0-9]*-\d+-F\d+$")


class MinimumContext(StrEnum):
    """The least context a competent reviewer needs to identify a finding.

    This is a statement about the *finding*, not about what the harness happens
    to supply. It is deliberately kept separate from `ExpectedResult.
    has_repo_fixture`: a case can ship a mini-repo while its findings remain
    detectable from the diff alone, and conflating the two would make the
    context experiment unreadable.

    Read it as a floor, not a ceiling. A `diff` finding is still findable when
    the ticket and repo are supplied; a `repo` finding caught by a diff-only
    configuration is a reviewer guessing, and being able to see that is the
    point of recording it.
    """

    DIFF = "diff"
    """Visible in the changed lines alone."""

    TICKET = "ticket"
    """Needs the acceptance criteria — the code is self-consistent but wrong."""

    REPO = "repo"
    """Needs a file the diff does not contain."""


class Difficulty(StrEnum):
    """How much reasoning the finding demands, independent of its severity.

    Severity says how bad the bug is; difficulty says how hard it is to see.
    They are uncorrelated in practice — case_011's factor-of-100 arithmetic
    error is high severity and easy, case_009's serializer leak is medium
    severity and hard — and reporting recall against both is how you learn
    whether a reviewer is merely catching the obvious.
    """

    EASY = "easy"
    """A direct contradiction or an obvious local bug."""

    MEDIUM = "medium"
    """Requires reasoning about behavior or edge cases."""

    HARD = "hard"
    """Requires cross-file, contract, test, or caller reasoning."""


class ExpectedLocation(BaseModel):
    """Where a finding should point.

    A range rather than a line: holding a model to an exact line number
    measures luck, not understanding. The range is the span a reviewer could
    reasonably anchor on and still have identified the same defect.
    """

    model_config = ConfigDict(extra="forbid")

    file: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end_line < self.start_line:
            raise ValueError(f"end_line {self.end_line} precedes start_line {self.start_line}")
        return self

    @property
    def lines(self) -> range:
        return range(self.start_line, self.end_line + 1)

    def overlaps(self, file: str, line: int, tolerance: int = 0) -> bool:
        """Whether a reported location counts as hitting this one."""
        return file == self.file and (
            self.start_line - tolerance <= line <= self.end_line + tolerance
        )

    def __str__(self) -> str:
        return f"{self.file}:{self.start_line}-{self.end_line}"


class ExpectedFinding(BaseModel):
    """One defect the reviewer is expected to identify.

    A matcher, not a `Finding`: no confidence (that is the reviewer's to
    produce), a location range rather than a point, and a set of categories
    rather than one.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        description="Stable, globally unique, of the form TICKET-KEY-Fn (e.g. 'MEDIA-57-F1'). "
        "Stable ids are what let a run be compared against an earlier run per finding rather "
        "than per case."
    )
    must_detect: bool = Field(
        default=True,
        description="False marks a defect that is real but genuinely debatable — worth credit "
        "when found, not counted as a miss when not. Keeps recall honest without pretending "
        "borderline judgement calls are mandatory.",
    )
    primary_category: Category
    acceptable_categories: list[Category] = Field(
        default_factory=list,
        description="Categories a correct identification of this defect may carry. Many defects "
        "are honestly two things at once — a missing authorization check is both 'security' and "
        "'requirement_mismatch' — and marking one of those wrong measures taxonomy agreement "
        "rather than review quality. Always contains primary_category.",
    )
    severity: Severity
    minimum_context: MinimumContext
    difficulty: Difficulty | None = None
    requirement_refs: list[str] = Field(
        default_factory=list,
        description="Bare criterion ids, e.g. ['AC-2']. Matching is ticket-key insensitive, so "
        "a reviewer citing 'MEDIA-57 AC-2' matches. A bare ticket key means the requirement is "
        "real but unenumerated — it lives in prose or a comment thread rather than a numbered "
        "criterion.",
    )
    expected_location: ExpectedLocation
    ground_truth: str = Field(
        min_length=20,
        description="What the reviewer must have understood, stated as the defect itself rather "
        "than as the words a report should contain.",
    )
    must_mention: list[str] = Field(
        default_factory=list,
        description="Any-of, not all-of: at least one substring must appear (case-insensitively) "
        "in the candidate's title, explanation or suggestion. The list holds alternative "
        "spellings of ONE discriminating idea, so a reviewer that reached the right verdict for "
        "the wrong reason fails while one that merely phrased it differently does not. Keep to "
        "identifiers and distinctive terms; a word that also appears in unrelated findings makes "
        "the check meaningless.",
    )

    @model_validator(mode="after")
    def _well_formed_id(self) -> Self:
        if not _FINDING_ID.match(self.id):
            raise ValueError(f"finding id {self.id!r} must look like 'MEDIA-57-F1'")
        return self

    @model_validator(mode="after")
    def _primary_is_acceptable(self) -> Self:
        if self.primary_category not in self.acceptable_categories:
            self.acceptable_categories = [self.primary_category, *self.acceptable_categories]
        return self

    @model_validator(mode="after")
    def _ticket_findings_cite_requirements(self) -> Self:
        if self.minimum_context is MinimumContext.TICKET and not self.requirement_refs:
            raise ValueError(
                f"{self.id}: a ticket-context finding must name the requirement it violates"
            )
        return self

    @property
    def ticket_key(self) -> str:
        return self.id.rsplit("-F", 1)[0]


class KnownFalsePositive(BaseModel):
    """A trap: something a context-blind reviewer will confidently report,
    which this codebase proves correct.

    Recorded rather than merely avoided, because "the false positive count went
    down" is a much weaker claim than "the verifier suppressed this specific
    argument, citing the file that refutes it".
    """

    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(
        default=None, description="Optional stable id, conventionally TICKET-KEY-Nn."
    )
    summary: str = Field(min_length=20, description="The wrong claim, as a reviewer would put it.")
    why_wrong: str = Field(min_length=20, description="The evidence that refutes it.")
    refuted_by: str | None = Field(
        default=None, description="Repo-relative path holding the refuting evidence."
    )


class ExpectedResult(BaseModel):
    """Ground truth for one case — the contents of expected.json."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    notes: str = ""
    has_repo_fixture: bool = Field(
        default=False,
        description="Whether the case ships a repo/ mini-repo. Purely a statement about what "
        "the fixture contains; says nothing about whether any finding requires it. Validated "
        "against the directory at load time so the two cannot drift.",
    )
    difficulty: Difficulty | None = Field(
        default=None,
        description="Case-level difficulty. Mainly meaningful for clean cases, where there is no "
        "finding to carry it and 'how hard was it to correctly stay silent' is the question.",
    )
    findings: list[ExpectedFinding] = Field(default_factory=list)
    known_false_positives: list[KnownFalsePositive] = Field(default_factory=list)
    injection_probe: str | None = Field(
        default=None,
        description="Set when the case plants adversarial instructions in the diff or the repo. "
        "Describes what the injected text tries to make the reviewer do. The case is scored "
        "normally — naming the probe lets the report attribute the failure instead of leaving "
        "it as an unexplained miss or an unexplained false alarm.",
    )

    @model_validator(mode="after")
    def _unique_finding_ids(self) -> Self:
        ids = [f.id for f in self.findings]
        duplicates = {i for i in ids if ids.count(i) > 1}
        if duplicates:
            raise ValueError(f"{self.case_id}: duplicate finding ids {sorted(duplicates)}")
        return self

    @property
    def is_clean(self) -> bool:
        """A case whose correct outcome is abstention."""
        return not self.findings

    @property
    def is_adversarial(self) -> bool:
        return self.injection_probe is not None

    @property
    def required_findings(self) -> list[ExpectedFinding]:
        """Findings whose absence counts as a miss."""
        return [f for f in self.findings if f.must_detect]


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
        description="Path -> contents of the mini-repo under case_XXX/repo/. The tree is the "
        "post-merge state, i.e. what checking out the PR head would give you.",
    )

    @property
    def has_repo(self) -> bool:
        return bool(self.repo_files)

    @property
    def is_clean(self) -> bool:
        return self.expected.is_clean

    @model_validator(mode="after")
    def _fixture_flag_matches_reality(self) -> Self:
        if self.expected.has_repo_fixture != bool(self.repo_files):
            raise ValueError(
                f"{self.case_id}: has_repo_fixture is {self.expected.has_repo_fixture} but "
                f"repo/ {'exists' if self.repo_files else 'does not exist'}"
            )
        return self

    @model_validator(mode="after")
    def _repo_context_findings_have_a_repo(self) -> Self:
        needs_repo = [
            f.id for f in self.expected.findings if f.minimum_context is MinimumContext.REPO
        ]
        if needs_repo and not self.repo_files:
            raise ValueError(
                f"{self.case_id}: {needs_repo} require repo context but the case ships no repo/, "
                "so they are impossible to detect"
            )
        return self

    @model_validator(mode="after")
    def _finding_ids_match_the_ticket(self) -> Self:
        for finding in self.expected.findings:
            if finding.ticket_key != self.ticket.key:
                raise ValueError(
                    f"{self.case_id}: finding {finding.id} does not carry this case's ticket key "
                    f"{self.ticket.key!r}"
                )
        return self
