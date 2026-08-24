#!/usr/bin/env python3
"""Validate the evaluation dataset.

Ground truth that is subtly wrong is worse than no ground truth: every metric
downstream inherits the error, and a reviewer gets marked wrong for being
right. This script is the guard. Run it after touching anything under evals/.

    python scripts/validate_evals.py

Checks, in order of how quietly they fail if unchecked:

1.  Every case parses against the Pydantic schemas, and each finding id is
    globally unique.
2.  Every hunk header's declared counts match its body — a wrong count shifts
    every post-change line number after it.
3.  Every expected location names a file that appears in the patch or repo.
4.  Every expected location lands on lines the patch actually produces, and
    diff-context findings overlap at least one *added* line.
5.  Where a mini-repo duplicates a file the patch adds, the two agree.
6.  Every `refuted_by` path resolves.
7.  Dataset balance: the clean/defect ratio, and coverage of every dimension
    the report breaks down by.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from app.evals.datasets import load_all  # noqa: E402
from app.evals.diffs import FilePatch, check_hunk_counts, parse_patch  # noqa: E402
from app.models.evals import EvalCase, MinimumContext  # noqa: E402

# The dataset exists to measure precision as much as recall, so the clean share
# is a first-class property of it. Below this band a reviewer can score well by
# assuming every PR is broken; above it, recall is measured on too little.
MIN_CLEAN_SHARE = 0.25
MAX_CLEAN_SHARE = 0.45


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
        location = expected.expected_location
        if location.file not in known_files:
            problems.append(
                f"{expected.id}: file {location.file!r} is in neither the patch nor repo/ "
                f"(patch has {sorted(by_path)})"
            )
            continue

        patch = by_path.get(location.file)
        if patch is None:
            continue  # Repo-only file; the patch cannot constrain its lines.

        produced = patch.new_line_numbers()
        outside = [n for n in location.lines if n not in produced]
        if outside:
            problems.append(
                f"{expected.id}: {location} includes lines {outside[:5]} that the patch does "
                f"not produce (patch covers {min(produced)}-{max(produced)})"
            )

        if expected.minimum_context is MinimumContext.DIFF:
            if not patch.added_line_numbers() & set(location.lines):
                problems.append(
                    f"{expected.id}: minimum_context is 'diff' but {location} touches no added "
                    "line, so the defect is not visible in the diff"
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

    seen_ids: dict[str, str] = {}
    print(f"{'case':<10} {'kind':<6} {'find':>4} {'traps':>5} {'repo':>4}  contexts")
    print("-" * 66)
    for case in cases:
        patches = parse_patch(case.diff)
        problems = check_case(case, patches)

        for finding in case.expected.findings:
            if finding.id in seen_ids:
                problems.append(
                    f"finding id {finding.id} is also used by {seen_ids[finding.id]}"
                )
            seen_ids[finding.id] = case.case_id

        if problems:
            all_problems[case.case_id] = problems

        contexts = ",".join(
            sorted({f.minimum_context.value for f in case.expected.findings})
        ) or "—"
        print(
            f"{case.case_id:<10} {('CLEAN' if case.is_clean else 'defect'):<6} "
            f"{len(case.expected.findings):>4} {len(case.expected.known_false_positives):>5} "
            f"{('yes' if case.has_repo else 'no'):>4}  {contexts}"
        )

    findings = [f for c in cases for f in c.expected.findings]
    clean = [c for c in cases if c.is_clean]
    context_counts = Counter(f.minimum_context.value for f in findings)
    category_counts = Counter(f.primary_category.value for f in findings)
    severity_counts = Counter(f.severity.value for f in findings)
    difficulty_counts = Counter(
        f.difficulty.value for f in findings if f.difficulty is not None
    )
    adversarial = [c for c in cases if c.expected.is_adversarial]
    no_criteria = [c for c in cases if not c.ticket.acceptance_criteria]
    optional = [f for f in findings if not f.must_detect]
    multi = [c for c in cases if len(c.expected.findings) > 1]
    modifications = sum(
        1 for c in cases for p in parse_patch(c.diff) if not p.is_new_file and not p.is_deleted
    )
    clean_share = len(clean) / len(cases)

    print("-" * 66)
    traps = sum(len(c.expected.known_false_positives) for c in cases)
    print(
        f"{len(cases)} cases ({len(cases) - len(clean)} with defects, {len(clean)} clean), "
        f"{len(findings)} expected findings, {traps} recorded traps"
    )
    print(f"  clean share:  {clean_share:.0%}  {[c.case_id for c in clean]}")
    print(f"  min context:  {dict(context_counts)}")
    print(f"  category:     {dict(category_counts)}")
    print(f"  severity:     {dict(severity_counts)}")
    print(f"  difficulty:   {dict(difficulty_counts)}")
    print(f"  multi-finding:{[c.case_id for c in multi]}")
    print(f"  optional:     {[f.id for f in optional]}")
    print(f"  no-AC ticket: {[c.case_id for c in no_criteria]}")
    print(f"  injection:    {[c.case_id for c in adversarial]}")
    print(f"  modified-file patches: {modifications}")

    # Each warning names a metric that becomes uncomputable, or a bias that
    # becomes invisible, if the dataset drifts past it.
    warnings: list[str] = []
    if clean_share < MIN_CLEAN_SHARE:
        warnings.append(
            f"Only {clean_share:.0%} of cases are clean (want {MIN_CLEAN_SHARE:.0%}+). "
            "A reviewer can score well by assuming every PR is broken."
        )
    if clean_share > MAX_CLEAN_SHARE:
        warnings.append(
            f"{clean_share:.0%} of cases are clean (want under {MAX_CLEAN_SHARE:.0%}). "
            "Recall is being measured on too few defects."
        )
    if not any(c.has_repo and c.is_clean for c in cases):
        warnings.append(
            "No clean case ships a repo — nothing measures whether context REMOVES a "
            "false positive, only whether it finds bugs."
        )
    for dimension, counts in (
        ("minimum_context", context_counts),
        ("severity", severity_counts),
        ("difficulty", difficulty_counts),
    ):
        if len(counts) < 3:
            warnings.append(f"recall_by_{dimension} has fewer than three groups to compare.")
    if not category_counts.get("correctness"):
        warnings.append("No correctness finding — Stage B's first category is untested.")
    if not multi:
        warnings.append("No multi-finding case — per-finding scoring is untested.")
    if not no_criteria:
        warnings.append(
            "Every ticket has acceptance criteria — the extractor is only tested on tidy input."
        )
    if not adversarial:
        warnings.append("No injection probe — plan section 9's defence is unmeasured.")
    if modifications == 0:
        warnings.append(
            "Every patch adds a whole new file — no case tests reading around a change."
        )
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
