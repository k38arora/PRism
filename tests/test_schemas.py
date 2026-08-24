"""Tests for the finding contract.

These pin the guarantees the rest of the system is allowed to assume — in
particular that an unevidenced or unattributed finding cannot be constructed
at all, so no prompt regression can quietly start emitting one.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import (
    Category,
    EvidenceRef,
    Finding,
    Severity,
    VerificationResult,
    VerifiedFinding,
)


def make_finding(**overrides) -> Finding:
    defaults = dict(
        category=Category.SECURITY,
        severity=Severity.HIGH,
        location={"file": "src/orders/getOrder.route.ts", "line": 11},
        title="Order lookup is not scoped to the caller",
        explanation=(
            "findById is called with the path parameter alone, so any authenticated "
            "customer can read any order by changing the id in the URL."
        ),
        evidence=["src/orders/getOrder.route.ts:11"],
        suggestion="Filter the lookup by req.user.customerId and return 404 on mismatch.",
        confidence=0.9,
    )
    return Finding(**{**defaults, **overrides})


def test_evidence_accepts_compact_string_form() -> None:
    finding = make_finding(evidence=["src/a.ts:81", {"file": "src/b.ts", "line": 12}])
    assert [str(e) for e in finding.evidence] == ["src/a.ts:81", "src/b.ts:12"]


def test_evidence_rejects_a_bare_filename() -> None:
    with pytest.raises(ValidationError, match="must be 'file:line'"):
        EvidenceRef.model_validate("src/a.ts")


def test_finding_requires_at_least_one_piece_of_evidence() -> None:
    with pytest.raises(ValidationError):
        make_finding(evidence=[])


def test_requirement_mismatch_must_cite_a_requirement() -> None:
    with pytest.raises(ValidationError, match="must cite at least one requirement_ref"):
        make_finding(category=Category.REQUIREMENT_MISMATCH, requirement_refs=[])


def test_requirement_mismatch_is_accepted_with_a_citation() -> None:
    finding = make_finding(
        category=Category.REQUIREMENT_MISMATCH, requirement_refs=["PAY-142 AC-1"]
    )
    assert finding.requirement_refs == ["PAY-142 AC-1"]


@pytest.mark.parametrize("category", [Category.CORRECTNESS, Category.MISSING_EDGE_CASE])
def test_bug_findings_must_describe_a_concrete_failure(category: Category) -> None:
    with pytest.raises(ValidationError, match="failure_scenario"):
        make_finding(category=category)

    assert make_finding(
        category=category, failure_scenario="A product with zero reviews renders 'NaN out of 5'."
    )


@pytest.mark.parametrize(
    ("field", "stub"),
    [("title", "TODO"), ("explanation", "Looks wrong."), ("suggestion", "...")],
)
def test_stub_text_cannot_satisfy_the_length_floors(field: str, stub: str) -> None:
    """The min_length floors are what stop a model from emitting a finding it
    has nothing to say about. A vague comment should be unrepresentable."""
    with pytest.raises(ValidationError, match="at least"):
        make_finding(**{field: stub})


def test_confidence_is_bounded() -> None:
    with pytest.raises(ValidationError):
        make_finding(confidence=1.4)


def test_verified_finding_multiplies_confidences() -> None:
    verified = VerifiedFinding(
        finding=make_finding(confidence=0.9),
        verification=VerificationResult(
            supported=True, reason="The handler has no ownership check.", confidence=0.8
        ),
    )
    assert verified.surfaced
    assert verified.final_confidence == pytest.approx(0.72)


def test_unsupported_finding_is_not_surfaced() -> None:
    verified = VerifiedFinding(
        finding=make_finding(),
        verification=VerificationResult(
            supported=False,
            reason="Idempotency is implemented in PaymentService.execute().",
            confidence=0.97,
        ),
    )
    assert not verified.surfaced
