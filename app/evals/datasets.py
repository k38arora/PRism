"""Loading evaluation cases from disk.

A case directory looks like:

    evals/case_001/
        ticket.md        # Jira-shaped ticket (see parse_ticket for the format)
        diff.patch       # unified diff, the PR under review
        expected.json    # ground truth (app.models.evals.ExpectedResult)
        before.ts        # optional: pre-change source, for single-file cases
        repo/            # optional: mini-repo, for cases needing repo context

Everything is loaded and validated eagerly so a malformed case fails at load
time rather than halfway through an expensive eval run.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.models.evals import EvalCase, ExpectedResult
from app.models.ticket import TicketContext

EVALS_ROOT = Path(__file__).resolve().parents[2] / "evals"

_HEADING = re.compile(r"^##\s+(?P<name>.+?)\s*$", re.MULTILINE)
_TITLE = re.compile(r"^#\s+(?P<key>[A-Z][A-Z0-9]+-\d+)\s*[—:-]\s*(?P<title>.+?)\s*$", re.MULTILINE)
_BULLET = re.compile(r"^\s*[-*]\s+(?P<text>.+?)\s*$", re.MULTILINE)


def parse_ticket(markdown: str) -> TicketContext:
    """Parse a Jira-shaped ticket.

    Expected shape:

        # PAY-142 — Short title

        ## Description
        Free prose.

        ## Acceptance Criteria
        - AC-1: ...
        - AC-2: ...

        ## Comments
        - alice: ...

    The acceptance criteria are kept as raw strings on purpose. Turning them
    into atomic `Requirement`s is the requirement extractor's job (Stage A),
    and doing it here with a regex would quietly do the model's work for it
    and make Stage A look better than it is.
    """
    title_match = _TITLE.search(markdown)
    if not title_match:
        raise ValueError("ticket.md must start with '# KEY — Title'")

    sections: dict[str, str] = {}
    headings = list(_HEADING.finditer(markdown))
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(markdown)
        sections[heading["name"].strip().lower()] = markdown[heading.end() : end].strip()

    def bullets(section: str) -> list[str]:
        return [m["text"] for m in _BULLET.finditer(sections.get(section, ""))]

    return TicketContext(
        key=title_match["key"],
        title=title_match["title"],
        description=sections.get("description", ""),
        acceptance_criteria=bullets("acceptance criteria"),
        relevant_comments=bullets("comments"),
    )


def _load_repo_files(repo_dir: Path) -> dict[str, str]:
    """Read the mini-repo, keyed by path relative to the repo root."""
    if not repo_dir.is_dir():
        return {}
    return {
        str(path.relative_to(repo_dir)): path.read_text()
        for path in sorted(repo_dir.rglob("*"))
        if path.is_file() and not path.name.startswith(".")
    }


def load_case(case_dir: Path) -> EvalCase:
    """Load and validate a single case directory."""
    case_dir = Path(case_dir)
    required = {"ticket.md", "diff.patch", "expected.json"}
    missing = sorted(name for name in required if not (case_dir / name).is_file())
    if missing:
        raise FileNotFoundError(f"{case_dir.name}: missing {', '.join(missing)}")

    ticket_markdown = (case_dir / "ticket.md").read_text()
    expected = ExpectedResult.model_validate_json((case_dir / "expected.json").read_text())
    if expected.case_id != case_dir.name:
        raise ValueError(
            f"{case_dir.name}: expected.json declares case_id {expected.case_id!r}"
        )

    return EvalCase(
        case_id=case_dir.name,
        path=case_dir,
        ticket=parse_ticket(ticket_markdown),
        ticket_markdown=ticket_markdown,
        diff=(case_dir / "diff.patch").read_text(),
        expected=expected,
        repo_files=_load_repo_files(case_dir / "repo"),
    )


def load_all(root: Path | None = None) -> list[EvalCase]:
    """Load every case_* directory under `root`, sorted by case id."""
    root = Path(root) if root is not None else EVALS_ROOT
    dirs = sorted(p for p in root.glob("case_*") if p.is_dir())
    if not dirs:
        raise FileNotFoundError(f"No case_* directories found under {root}")
    return [load_case(d) for d in dirs]
