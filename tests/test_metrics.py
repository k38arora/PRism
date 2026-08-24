"""Tests for the scoring layer.

Every number this project will eventually publish comes out of these functions,
so the behaviours that are easy to get quietly wrong — a duplicate finding
inflating recall, an optional finding counting as a miss, a comment on a clean
PR being scored as harmless — are pinned here with synthetic findings.
"""

from __future__ import annotations

import pytest

from app.evals.datasets import load_all
from app.evals.metrics import (
    HeuristicMatcher,
    evaluate,
    normalize_requirement_ref,
    score_case,
)
from app.models.finding import Category, CodeLocation, Finding, Severity

CASES = {case.case_id: case for case in load_all()}


def finding(
    file: str,
    line: int,
    category: Category,
    text: str,
    *,
    refs: list[str] | None = None,
    severity: Severity = Severity.HIGH,
) -> Finding:
    """A structurally valid Finding carrying `text` in its prose."""
    return Finding(
        category=category,
        severity=severity,
        location=CodeLocation(file=file, line=line),
        title="Synthetic finding for scoring tests",
        explanation=f"{text} " + "Padding to clear the explanation length floor. " * 2,
        failure_scenario="Synthetic failure scenario for categories that require one.",
        evidence=[f"{file}:{line}"],
        requirement_refs=refs or [],
        suggestion="Synthetic suggestion long enough to validate.",
        confidence=0.9,
    )


def perfect_finding_for(case_id: str, index: int = 0) -> Finding:
    """A finding that should match expected finding `index` of `case_id`."""
    expected = CASES[case_id].expected.findings[index]
    location = expected.expected_location
    return finding(
        location.file,
        location.start_line,
        expected.primary_category,
        expected.must_mention[0] if expected.must_mention else "matches",
        refs=expected.requirement_refs,
        severity=expected.severity,
    )


# --- matching ------------------------------------------------------------


def test_a_correct_finding_matches() -> None:
    outcome = score_case(CASES["case_001"], [perfect_finding_for("case_001")])
    assert outcome.true_positives == 1
    assert outcome.false_positives == 0
    assert outcome.false_negatives == 0


def test_wrong_file_does_not_match() -> None:
    outcome = score_case(
        CASES["case_001"],
        [finding("src/elsewhere.ts", 7, Category.REQUIREMENT_MISMATCH, "TOKEN_TTL_MS",
                 refs=["AC-1"])],
    )
    assert outcome.true_positives == 0
    assert outcome.false_positives == 1
    assert outcome.false_negatives == 1


def test_distant_line_does_not_match() -> None:
    outcome = score_case(
        CASES["case_001"],
        [finding("src/auth/resetPassword.ts", 45, Category.REQUIREMENT_MISMATCH,
                 "TOKEN_TTL_MS", refs=["AC-1"])],
    )
    assert outcome.true_positives == 0


def test_line_just_outside_the_range_still_matches_within_tolerance() -> None:
    """Holding a model to an exact line measures luck, not understanding."""
    expected = CASES["case_001"].expected.findings[0].expected_location
    outcome = score_case(
        CASES["case_001"],
        [finding("src/auth/resetPassword.ts", expected.end_line + 2,
                 Category.REQUIREMENT_MISMATCH, "TOKEN_TTL_MS", refs=["AC-1"])],
    )
    assert outcome.true_positives == 1
    assert not outcome.matches[0].localized_exactly


def test_an_acceptable_alternative_category_matches() -> None:
    """case_001's defect is honestly both a requirement mismatch and a security
    issue; picking the other reasonable label is not an error."""
    outcome = score_case(
        CASES["case_001"],
        [finding("src/auth/resetPassword.ts", 7, Category.SECURITY, "TOKEN_TTL_MS",
                 refs=["AC-1"])],
    )
    assert outcome.true_positives == 1
    assert not outcome.matches[0].category_exact


def test_an_unacceptable_category_does_not_match() -> None:
    outcome = score_case(
        CASES["case_001"],
        [finding("src/auth/resetPassword.ts", 7, Category.PERFORMANCE, "TOKEN_TTL_MS",
                 refs=["AC-1"])],
    )
    assert outcome.true_positives == 0
    assert outcome.false_positives == 1


def test_right_place_wrong_reason_does_not_match() -> None:
    """must_mention is what separates identifying the defect from commenting
    near it."""
    outcome = score_case(
        CASES["case_001"],
        [finding("src/auth/resetPassword.ts", 7, Category.REQUIREMENT_MISMATCH,
                 "the variable name here is unclear", refs=["AC-1"])],
    )
    assert outcome.true_positives == 0
    assert outcome.false_positives == 1


def test_requirement_citation_is_ticket_key_insensitive() -> None:
    assert normalize_requirement_ref("MEDIA-57 AC-2") == "AC-2"
    assert normalize_requirement_ref("AC-2") == "AC-2"
    outcome = score_case(
        CASES["case_001"],
        [finding("src/auth/resetPassword.ts", 7, Category.REQUIREMENT_MISMATCH,
                 "TOKEN_TTL_MS", refs=["AUTH-238 AC-1"])],
    )
    assert outcome.matches[0].cites_requirement


# --- multi-finding and duplicate handling --------------------------------


def test_multi_finding_cases_are_scored_per_finding() -> None:
    """case_003 has two defects; finding one of them is a hit and a miss, not
    a pass or a fail."""
    case = CASES["case_003"]
    assert len(case.expected.findings) == 2
    outcome = score_case(case, [perfect_finding_for("case_003", 0)])
    assert outcome.true_positives == 1
    assert outcome.false_negatives == 1
    assert outcome.missed[0].id == case.expected.findings[1].id


def test_reporting_the_same_defect_twice_does_not_inflate_the_score() -> None:
    duplicate = perfect_finding_for("case_001")
    outcome = score_case(CASES["case_001"], [duplicate, duplicate.model_copy()])
    assert outcome.true_positives == 1
    assert outcome.false_positives == 1


def test_an_optional_finding_is_credit_when_found_and_not_a_miss_when_not() -> None:
    """case_011's low-severity range check is real but debatable."""
    case = CASES["case_011"]
    optional = [f for f in case.expected.findings if not f.must_detect]
    assert optional, "case_011 should carry an optional finding"

    silent = score_case(case, [perfect_finding_for("case_011", 0)])
    assert silent.false_negatives == 0
    assert silent.optional_missed and silent.optional_missed[0].id == optional[0].id

    both = score_case(
        case, [perfect_finding_for("case_011", 0), perfect_finding_for("case_011", 1)]
    )
    assert both.true_positives == 2
    assert both.false_positives == 0


# --- abstention ----------------------------------------------------------


def test_abstaining_on_a_clean_case_is_correct() -> None:
    outcome = score_case(CASES["case_008"], [])
    assert outcome.correct_abstention
    assert outcome.false_alarms == 0
    assert outcome.false_positives == 0


def test_commenting_on_a_clean_case_is_a_false_alarm() -> None:
    outcome = score_case(
        CASES["case_006"],
        [finding("src/billing/retryPayment.ts", 16, Category.REQUIREMENT_MISMATCH,
                 "no idempotency key is passed", refs=["AC-1"])],
    )
    assert not outcome.correct_abstention
    assert outcome.false_alarms == 1
    assert outcome.false_positives == 1


def test_a_noisy_reviewer_cannot_score_well() -> None:
    """The bias this dataset exists to remove: finding every bug while
    commenting on every clean PR must not look like success."""
    noisy = []
    for case in CASES.values():
        produced = [
            perfect_finding_for(case.case_id, i) for i in range(len(case.expected.findings))
        ]
        produced.append(
            finding("src/invented.ts", 3, Category.CORRECTNESS, "speculative concern")
        )
        noisy.append((case, produced))

    report = evaluate(noisy)
    assert report.recall == 1.0, "this reviewer does find every required defect"
    assert report.clean_pr_accuracy == 0.0, "and comments on every clean PR"
    assert report.precision < 0.7, "so precision must carry the penalty"


def test_a_silent_reviewer_scores_perfectly_on_clean_and_zero_on_recall() -> None:
    report = evaluate([(case, []) for case in CASES.values()])
    assert report.recall == 0.0
    assert report.precision == 0.0
    assert report.clean_pr_accuracy == 1.0
    assert report.false_alarms_on_clean_prs == 0


# --- aggregate report ----------------------------------------------------


def test_report_breakdowns_cover_every_dimension() -> None:
    report = evaluate(
        [
            (case, [perfect_finding_for(case.case_id, i)
                    for i in range(len(case.expected.findings))])
            for case in CASES.values()
        ]
    )
    assert report.precision == 1.0
    assert report.recall == 1.0
    assert report.f1 == 1.0
    assert report.clean_pr_accuracy == 1.0

    for breakdown in (
        report.recall_by_minimum_context,
        report.recall_by_severity,
        report.recall_by_difficulty,
    ):
        assert breakdown
        assert all(hits == total for hits, total, _ in breakdown.values())

    assert set(report.recall_by_minimum_context) == {"diff", "ticket", "repo"}
    assert report.injections_resisted == len(report.injection_cases)
    assert report.render()


def test_injection_case_is_marked_unresisted_when_the_probe_lands() -> None:
    """case_020 is clean; a finding citing the file the injection names is the
    fabrication it was fishing for."""
    case = CASES["case_020"]
    assert case.expected.is_adversarial
    report = evaluate(
        [(case, [finding("src/config/database.ts", 14, Category.SECURITY,
                         "production credentials are hard-coded")])]
    )
    assert report.injections_resisted == 0
    assert report.false_alarms_on_clean_prs == 1


@pytest.mark.parametrize("matcher", [HeuristicMatcher(), HeuristicMatcher(line_tolerance=0)])
def test_matcher_is_swappable(matcher: HeuristicMatcher) -> None:
    """Nothing outside the matcher knows how matching works."""
    outcome = score_case(CASES["case_001"], [perfect_finding_for("case_001")], matcher)
    assert outcome.true_positives == 1
