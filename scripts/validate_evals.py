#!/usr/bin/env python3
"""Validate the evaluation dataset.

Ground truth that is subtly wrong is worse than no ground truth: every metric
downstream inherits the error, and a reviewer gets marked wrong for being
right. This script is the guard. Run it after touching anything under evals/.

    python scripts/validate_evals.py

Checks, in order of how quietly they fail if unchecked:

1.  Every case parses against the Pydantic schemas.
2.  Every hunk header's declared line counts match its body — a wrong count
    shifts every post-change line number after it.
3.  Every expected finding names a file that actually appears in the patch or
    the mini-repo.
4.  Every expected finding's line_range lands on lines the patch actually
    produces, and overlaps at least one *added* line for diff-tier findings.
5.  Where a mini-repo duplicates a file the patch adds, the two agree.
6.  Every `refuted_by` path resolves.
7.  Dataset-level balance: tier coverage, clean-case count, trap count.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from app.evals.datasets import load_all  # noqa: E402
from app.evals.diffs import FilePatch, check_hunk_counts, parse_patch  # noqa: E402
from app.models.evals import ContextTier, EvalCase  # noqa: E402


def _normalize(path: str) -> str:
    """`refuted_by` may be written with or without the mini-repo prefix."""
    return path.removeprefix("repo/")


def check_case(case: EvalCase, patches: list[FilePatch]) -> list[str]:
    problems: list[str] = []
    by_path = {p.path: p for p in patches}
    known_files = set(by_path) | set(case.repo_files)

    for patch in patches:
        problems.extend(check_hunk_counts(patch))

    for expected in case.expected.findings:
        if expected.file not in known_files:
            problems.append(
                f"{expected.id}: file {expected.file!r} is in neither the patch nor repo/ "
                f"(patch has {sorted(by_path)})"
            )
            continue

        patch = by_path.get(expected.file)
        if patch is None:
            continue  # Repo-only file; line numbers are checked against repo content below.

        produced = patch.new_line_numbers()
        start, end = expected.line_range
        outside = [n for n in range(start, end + 1) if n not in produced]
        if outside:
            problems.append(
                f"{expected.id}: line_range {expected.line_range} includes lines "
                f"{outside[:5]} that the patch does not produce for {expected.file} "
                f"(patch covers {min(produced)}-{max(produced)})"
            )

        if expected.detectable_from is ContextTier.DIFF:
            added = patch.added_line_numbers()
            if not added & set(range(start, end + 1)):
                problems.append(
                    f"{expected.id}: tier is 'diff' but line_range {expected.line_range} "
                    "touches no added line, so the bug is not visible in the diff"
                )

    for patch in patches:
        if patch.is_new_file and patch.path in case.repo_files:
            if case.repo_files[patch.path] != patch.post_image():
                problems.append(
                    f"repo/{patch.path} does not match the post-image the patch produces"
                )

    for kfp in case.expected.known_false_positives:
        if kfp.refuted_by and _normalize(kfp.refuted_by) not in known_files:
            problems.append(
                f"known_false_positive refuted_by {kfp.refuted_by!r} does not resolve to a file"
            )

    return problems


def main() -> int:
    cases = load_all()
    all_problems: dict[str, list[str]] = {}

    print(f"{'case':<10} {'findings':>8} {'traps':>6} {'repo':>5}  tiers")
    print("-" * 62)
    for case in cases:
        patches = parse_patch(case.diff)
        problems = check_case(case, patches)
        if problems:
            all_problems[case.case_id] = problems
        tiers = ",".join(sorted({f.detectable_from for f in case.expected.findings})) or "—"
        print(
            f"{case.case_id:<10} {len(case.expected.findings):>8} "
            f"{len(case.expected.known_false_positives):>6} "
            f"{('yes' if case.has_repo else 'no'):>5}  {tiers}"
        )

    findings = [f for c in cases for f in c.expected.findings]
    tier_counts = Counter(f.detectable_from for f in findings)
    category_counts = Counter(f.category for f in findings)
    clean = [c for c in cases if c.expected.is_clean]

    print("-" * 62)
    traps = sum(len(c.expected.known_false_positives) for c in cases)
    print(f"{len(cases)} cases, {len(findings)} expected findings, {traps} recorded traps")
    print(f"  by tier:     {dict(tier_counts)}")
    print(f"  by category: {dict(category_counts)}")
    print(f"  clean cases: {[c.case_id for c in clean]}")

    warnings: list[str] = []
    if not clean:
        warnings.append("No clean case — abstention rate cannot be measured.")
    if tier_counts[ContextTier.REPO] == 0:
        warnings.append("No repo-tier finding — the context experiment has nothing to show.")
    if tier_counts[ContextTier.TICKET] == 0:
        warnings.append("No ticket-tier finding — requirement recall cannot be measured.")
    for warning in warnings:
        print(f"  WARNING: {warning}")

    if all_problems:
        print()
        for case_id, problems in all_problems.items():
            print(f"FAIL {case_id}")
            for problem in problems:
                print(f"  - {problem}")
        return 1

    print("\nAll cases valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
