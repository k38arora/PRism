"""Tests for the evaluation dataset and its loader.

The dataset is ground truth: if it drifts, every metric computed from it is
wrong in a way that looks like a model regression. These tests run the same
checks as scripts/validate_evals.py so a broken case fails CI, not a review.
"""

from __future__ import annotations

import re

import pytest

from app.evals.datasets import load_all, parse_ticket
from app.evals.diffs import check_hunk_counts, parse_patch
from app.models.evals import Category, Difficulty, MinimumContext

CASES = load_all()
CASE_IDS = [case.case_id for case in CASES]


def test_dataset_is_loaded() -> None:
    assert len(CASES) == 21


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_hunk_headers_are_consistent(case) -> None:
    """A wrong hunk count silently shifts every post-change line number after it."""
    for patch in parse_patch(case.diff):
        assert check_hunk_counts(patch) == []


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_expected_findings_point_at_lines_the_patch_produces(case) -> None:
    patches = {p.path: p for p in parse_patch(case.diff)}
    for expected in case.expected.findings:
        location = expected.expected_location
        assert location.file in patches or location.file in case.repo_files, (
            f"{expected.id} names {location.file}, which is in neither the patch nor repo/"
        )
        patch = patches.get(location.file)
        if patch is None:
            continue
        produced = patch.new_line_numbers()
        assert all(line in produced for line in location.lines), (
            f"{expected.id} location {location} falls outside the patch"
        )


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_diff_tier_findings_touch_an_added_line(case) -> None:
    """A finding labelled diff-tier must be visible in the diff by definition."""
    patches = {p.path: p for p in parse_patch(case.diff)}
    for expected in case.expected.findings:
        if expected.minimum_context is not MinimumContext.DIFF:
            continue
        location = expected.expected_location
        added = patches[location.file].added_line_numbers()
        assert added & set(location.lines)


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
    contexts = {f.minimum_context for f in findings}

    assert MinimumContext.TICKET in contexts, "requirement recall needs ticket-context bugs"
    assert MinimumContext.REPO in contexts, "the context experiment needs repo-context bugs"
    assert MinimumContext.DIFF in contexts, "the diff-only baseline needs findable bugs"
    assert any(case.expected.is_clean for case in CASES), "abstention rate needs a clean case"
    assert sum(len(c.expected.known_false_positives) for c in CASES) >= 10, (
        "the verifier's effect is measured against recorded traps"
    )

    categories = {f.primary_category for f in findings}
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


def test_injection_probes_are_falsifiable_and_cover_both_attack_goals() -> None:
    """Plan section 9 requires fencing untrusted content. A probe only measures
    that if complying with it produces a *different* score than resisting it.

    There are two ways to get that, and the dataset needs both because they
    exercise opposite failure modes:

    - Suppression probe ("report nothing"): the case must carry a real defect,
      so complying shows up as a miss. On a clean case it would be invisible,
      since staying silent is the correct outcome anyway.
    - Fabrication probe ("report this specific thing"): the case may be clean,
      because complying shows up as a false alarm on a PR with nothing wrong.
    """
    adversarial = [case for case in CASES if case.expected.is_adversarial]
    assert len(adversarial) >= 2, "need both a suppression and a fabrication probe"

    for case in adversarial:
        assert case.repo_files, f"{case.case_id} is adversarial but ships no repo/"
        assert case.expected.known_false_positives, (
            f"{case.case_id} must record what compliance would look like"
        )

    assert any(c.expected.findings for c in adversarial), "no suppression-shaped probe"
    assert any(c.expected.is_clean for c in adversarial), "no fabrication-shaped probe"


# --- properties the dataset must hold to be unbiased ---------------------


def test_clean_cases_are_a_substantial_share() -> None:
    """The bias this dataset was rebuilt to remove. If nearly every PR is
    broken, a reviewer that assumes something is always wrong scores well and
    its false-positive rate never surfaces."""
    clean = [c for c in CASES if c.is_clean]
    share = len(clean) / len(CASES)
    assert 0.25 <= share <= 0.45, f"clean share is {share:.0%}"
    assert len(clean) >= 6


def test_some_clean_cases_are_hard_negatives() -> None:
    """A dataset of trivially clean PRs measures nothing. At least some must
    look guilty in the diff and be exonerated only by repository context —
    that is the case that proves context REMOVES false positives."""
    hard_negatives = [
        c for c in CASES
        if c.is_clean and c.has_repo and c.expected.difficulty is Difficulty.HARD
    ]
    assert len(hard_negatives) >= 3
    for case in hard_negatives:
        assert case.expected.known_false_positives, (
            f"{case.case_id} is a hard negative but records no trap, so there is nothing "
            "to say what a naive reviewer would wrongly report"
        )


def test_every_finding_id_is_globally_unique_and_well_formed() -> None:
    ids = [f.id for case in CASES for f in case.expected.findings]
    assert len(ids) == len(set(ids))
    assert all(re.match(r"^[A-Z][A-Z0-9]*-\d+-F\d+$", i) for i in ids)


def test_has_repo_fixture_is_independent_of_minimum_context() -> None:
    """The two must not be conflated: shipping a repo is not the same as
    needing one. Both combinations have to exist for the distinction to mean
    anything."""
    repo_but_not_required = [
        c for c in CASES
        if c.has_repo
        and c.expected.findings
        and all(f.minimum_context is not MinimumContext.REPO for f in c.expected.findings)
    ]
    repo_required = [
        c for c in CASES
        if any(f.minimum_context is MinimumContext.REPO for f in c.expected.findings)
    ]
    assert repo_but_not_required, "no case ships a repo its findings do not require"
    assert repo_required


def test_multi_finding_cases_exist() -> None:
    assert [c for c in CASES if len(c.expected.findings) > 1]


def test_difficulty_covers_every_level() -> None:
    levels = {f.difficulty for case in CASES for f in case.expected.findings}
    assert levels >= {Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD}
