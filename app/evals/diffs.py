"""A minimal unified-diff parser.

This exists because nearly everything downstream is expressed in terms of
*post-change* line numbers: findings point at them, `must_mention` evidence
cites them, and the eval grader scores localization against them. Reading
those numbers off a patch by eye is how eval datasets quietly go wrong, so
they get parsed instead.

Deliberately small. It handles the subset of unified diff that PR platforms
emit for text files and does not attempt renames-with-edits, binary patches,
or combined (merge) diffs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_DIFF_HEADER = re.compile(r"^diff --git a/(?P<old>.+?) b/(?P<new>.+)$")
_HUNK_HEADER = re.compile(
    r"^@@ -(?P<old_start>\d+)(?:,(?P<old_count>\d+))? "
    r"\+(?P<new_start>\d+)(?:,(?P<new_count>\d+))? @@"
)


@dataclass
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list[str] = field(default_factory=list)
    """Raw body lines, each still carrying its leading ' ', '+' or '-'."""

    @property
    def actual_old_count(self) -> int:
        return sum(1 for line in self.lines if line[:1] in {" ", "-"})

    @property
    def actual_new_count(self) -> int:
        return sum(1 for line in self.lines if line[:1] in {" ", "+"})

    def new_line_numbers(self) -> dict[int, str]:
        """Post-change line number -> text, for every line this hunk leaves in
        the new file (context and additions)."""
        numbered: dict[int, str] = {}
        cursor = self.new_start
        for line in self.lines:
            marker, text = line[:1], line[1:]
            if marker in {" ", "+"}:
                numbered[cursor] = text
                cursor += 1
        return numbered

    def added_line_numbers(self) -> set[int]:
        cursor = self.new_start
        added: set[int] = set()
        for line in self.lines:
            marker = line[:1]
            if marker == "+":
                added.add(cursor)
                cursor += 1
            elif marker == " ":
                cursor += 1
        return added


@dataclass
class FilePatch:
    old_path: str
    new_path: str
    is_new_file: bool = False
    is_deleted: bool = False
    hunks: list[Hunk] = field(default_factory=list)

    @property
    def path(self) -> str:
        """The path a finding should cite."""
        return self.old_path if self.is_deleted else self.new_path

    def new_line_numbers(self) -> dict[int, str]:
        numbered: dict[int, str] = {}
        for hunk in self.hunks:
            numbered.update(hunk.new_line_numbers())
        return numbered

    def added_line_numbers(self) -> set[int]:
        return set().union(*(h.added_line_numbers() for h in self.hunks)) if self.hunks else set()

    def post_image(self) -> str:
        """Reconstruct the new file's text.

        Only correct for a patch that covers the whole file — which is true for
        added files, and is why the eval validator uses it just for those.
        """
        numbered = self.new_line_numbers()
        return "".join(f"{numbered[n]}\n" for n in sorted(numbered))


def parse_patch(patch_text: str) -> list[FilePatch]:
    """Parse a multi-file unified diff."""
    files: list[FilePatch] = []
    current: FilePatch | None = None
    hunk: Hunk | None = None

    for raw in patch_text.splitlines():
        header = _DIFF_HEADER.match(raw)
        if header:
            current = FilePatch(old_path=header["old"], new_path=header["new"])
            files.append(current)
            hunk = None
            continue

        if current is None:
            continue

        if raw.startswith("new file mode"):
            current.is_new_file = True
            continue
        if raw.startswith("deleted file mode"):
            current.is_deleted = True
            continue
        if raw.startswith(("index ", "--- ", "+++ ", "similarity index", "rename ")):
            continue

        hunk_header = _HUNK_HEADER.match(raw)
        if hunk_header:
            hunk = Hunk(
                old_start=int(hunk_header["old_start"]),
                old_count=int(hunk_header["old_count"] or 1),
                new_start=int(hunk_header["new_start"]),
                new_count=int(hunk_header["new_count"] or 1),
            )
            current.hunks.append(hunk)
            continue

        if hunk is not None and raw[:1] in {" ", "+", "-"}:
            hunk.lines.append(raw)
        elif hunk is not None and raw == "":
            # git emits a bare empty line for an empty context line.
            hunk.lines.append(" ")

    return files


def check_hunk_counts(patch: FilePatch) -> list[str]:
    """Report hunk headers whose declared counts disagree with their bodies.

    A wrong count is invisible when you read the patch but silently shifts
    every post-change line number after it.
    """
    problems: list[str] = []
    for index, hunk in enumerate(patch.hunks, start=1):
        if hunk.old_count != hunk.actual_old_count:
            problems.append(
                f"{patch.path} hunk {index}: header declares -{hunk.old_start},{hunk.old_count} "
                f"but body has {hunk.actual_old_count} old-side lines"
            )
        if hunk.new_count != hunk.actual_new_count:
            problems.append(
                f"{patch.path} hunk {index}: header declares +{hunk.new_start},{hunk.new_count} "
                f"but body has {hunk.actual_new_count} new-side lines"
            )
    return problems
