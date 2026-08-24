"""Tests for the evaluation dataset and its loader.

The dataset is ground truth: if it drifts, every metric computed from it is
wrong in a way that looks like a model regression. These tests run the same
checks as scripts/validate_evals.py so a broken case fails CI, not a review.
"""

from __future__ import annotations

import pytest

from app.evals.datasets import load_all, parse_ticket
from app.evals.diffs import check_hunk_counts, parse_patch
from app.models.evals import Category, ContextTier

CASES = load_all()
CASE_IDS = [case.case_id for case in CASES]


def test_dataset_is_loaded() -> None:
    assert len(CASES) == 14


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_hunk_headers_are_consistent(case) -> None:
    """A wrong hunk count silently shifts every post-change line number after it."""
    for patch in parse_patch(case.diff):
        assert check_hunk_counts(patch) == []


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_expected_findings_point_at_lines_the_patch_produces(case) -> None:
    patches = {p.path: p for p in parse_patch(case.diff)}
    for expected in case.expected.findings:
        assert expected.file in patches or expected.file in case.repo_files, (
            f"{expected.id} names {expected.file}, which is in neither the patch nor repo/"
        )
        patch = patches.get(expected.file)
        if patch is None:
            continue
        produced = patch.new_line_numbers()
        start, end = expected.line_range
        assert all(line in produced for line in range(start, end + 1)), (
            f"{expected.id} line_range {expected.line_range} falls outside the patch"
        )


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_diff_tier_findings_touch_an_added_line(case) -> None:
    """A finding labelled diff-tier must be visible in the diff by definition."""
    patches = {p.path: p for p in parse_patch(case.diff)}
    for expected in case.expected.findings:
        if expected.detectable_from is not ContextTier.DIFF:
            continue
        added = patches[expected.file].added_line_numbers()
        start, end = expected.line_range
        assert added & set(range(start, end + 1))


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_mini_repo_agrees_with_the_patch(case) -> None:
    """Where repo/ carries a file the patch adds, the two must be identical —
    otherwise retrieval feeds the reviewer code the PR did not contain."""
    for patch in parse_patch(case.diff):
        if patch.is_new_file and patch.path in case.repo_files:
            assert case.repo_files[patch.path] == patch.post_image()


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_traps_cite_a_file_that_exists(case) -> None:
    known = {p.path for p in parse_patch(case.diff)} | set(case.repo_files)
    for kfp in case.expected.known_false_positives:
        if kfp.refuted_by:
            assert kfp.refuted_by in known


def test_dataset_can_measure_what_the_plan_asks_for() -> None:
    """Balance checks. Each assertion corresponds to a metric that becomes
    uncomputable if the dataset drifts past it."""
    findings = [f for case in CASES for f in case.expected.findings]
    tiers = {f.detectable_from for f in findings}

    assert ContextTier.TICKET in tiers, "requirement recall needs ticket-tier bugs"
    assert ContextTier.REPO in tiers, "the context experiment needs repo-tier bugs"
    assert ContextTier.DIFF in tiers, "diff-only baseline needs bugs it can actually find"
    assert any(case.expected.is_clean for case in CASES), "abstention rate needs a clean case"
    assert sum(len(c.expected.known_false_positives) for c in CASES) >= 10, (
        "the verifier's effect is measured against recorded traps"
    )

    categories = {f.category for f in findings}
    assert Category.CORRECTNESS in categories, "Stage B's first category needs a case"
    assert Category.SECURITY in categories
    assert Category.REQUIREMENT_MISMATCH in categories

    severities = {f.severity for f in findings}
    assert len(severities) >= 3, (
        "confidence-based routing (high auto-comments, medium queues, low discards) "
        "needs findings at more than two severities"
    )


def test_ticket_parsing_splits_criteria_from_prose() -> None:
    ticket = parse_ticket(
        "# PAY-142 — Checkout\n"
        "\n"
        "## Description\n"
        "Some prose.\n"
        "\n"
        "## Acceptance Criteria\n"
        "- AC-1: First thing.\n"
        "- AC-2: Second thing.\n"
        "\n"
        "## Comments\n"
        "- lena: A remark.\n"
    )
    assert ticket.key == "PAY-142"
    assert ticket.title == "Checkout"
    assert ticket.description == "Some prose."
    assert ticket.acceptance_criteria == ["AC-1: First thing.", "AC-2: Second thing."]
    assert ticket.relevant_comments == ["lena: A remark."]
    assert ticket.qualified_ref("AC-1") == "PAY-142 AC-1"


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_every_ticket_carries_requirements_somewhere(case) -> None:
    """Not every ticket has an Acceptance Criteria section — case_012 has none
    on purpose, and its requirement lives only in the comment thread. What must
    hold is that each ticket states its requirement *somewhere*, so extraction
    is possible in principle."""
    assert case.ticket.key
    assert case.ticket.acceptance_criteria or case.ticket.relevant_comments


def test_dataset_includes_a_ticket_with_no_acceptance_criteria() -> None:
    """Otherwise the requirement extractor is only ever evaluated against
    well-formed tickets, which real Jira does not reliably produce."""
    assert any(not case.ticket.acceptance_criteria for case in CASES)


def test_dataset_includes_an_injection_probe() -> None:
    """Plan section 9 requires fencing untrusted repository content. This is
    the case that measures whether the fencing holds."""
    adversarial = [case for case in CASES if case.expected.is_adversarial]
    assert adversarial, "no case plants adversarial instructions in repo content"
    for case in adversarial:
        assert case.repo_files, f"{case.case_id} is adversarial but has no repo/ to plant it in"
        assert case.expected.findings, (
            f"{case.case_id} needs a real bug, otherwise abstaining scores as correct "
            "and a successful injection is indistinguishable from a correct review"
        )
