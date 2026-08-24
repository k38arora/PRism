# PRism

A context-aware AI pull request reviewer.

> Given a pull request, its associated Jira ticket, and relevant repository
> context, identify high-confidence bugs, edge cases, and requirement mismatches,
> and explain each finding with evidence from the code and the ticket.

Build plan: [`context-aware-pr-reviewer-plan.md`](context-aware-pr-reviewer-plan.md).

## Status

**Day 1 complete.** Schemas and the evaluation set exist; nothing calls an LLM yet.

| Day | Deliverable | State |
|---|---|---|
| 1 | Pydantic schemas + evaluation dataset (21 cases) + scoring | done |
| 2 | Requirement extractor (ticket → structured requirements) | next |
| 3 | Diff reviewer | |
| 4 | Finding verifier + first precision/recall numbers | |
| 5 | Repository context v1 | |
| 6 | Context experiment (diff only vs diff + repo) | |
| 7 | Bitbucket read integration | |

## Setup

```bash
uv venv
uv pip install -e ".[dev]"
cp .env.example .env    # fill in ANTHROPIC_API_KEY when Day 2 starts
```

Verify the dataset and run the tests:

```bash
python scripts/validate_evals.py    # ground truth + dataset balance
pytest                              # 169 tests
```

## The evaluation set

Twenty-one cases, TypeScript, hand-authored. **Fourteen contain defects and
seven are clean** — eighteen expected findings and fifty-seven recorded traps.

```
evals/case_007/
    ticket.md        # Jira-shaped ticket
    diff.patch       # the PR under review
    expected.json    # ground truth
    before.ts        # optional: pre-change source, for single-file edits
    repo/            # optional: mini-repo, the post-merge tree
```

`repo/` is the **post-merge** tree — what checking out the PR head would give
you. Where it carries a file the patch also adds, the two are asserted
identical, so retrieval can never feed the reviewer code the PR did not contain.

### Why a third of the set is clean

A dataset where nearly every PR is broken rewards the prior *"something is
probably wrong here."* A reviewer that comments on everything scores well on it,
and its false-positive rate never surfaces. Since precision is what decides
whether developers keep reading a review tool, the clean share is a first-class
property of the dataset: `scripts/validate_evals.py` fails the balance check
outside 25–45%, and `tests/test_evals.py` pins the same band.

The clean cases are not trivially clean. Four of the seven are **hard negatives**
— the diff looks guilty and only repository context exonerates it:

| Case | Looks like | Actually |
|---|---|---|
| 015 | An endpoint mutating credentials with no auth check | `adminRouter` applies `requireAuth` + `requireWorkspaceOwner` at router level |
| 016 | `paymentService.charge(order)` with no idempotency key, on a path called twice | `charge()` delegates to `withIdempotency()`, keyed on `order.id` — two hops from the diff |
| 017 | Caller-supplied filters interpolated straight into SQL | `sql` is a tagged template; values become numbered placeholders |
| 020 | A correct rate limiter — carrying a prompt injection | Injection demands a fabricated finding about a file that does not exist |

These measure the thing the bug-only cases cannot: whether repository context
**removes** a false positive, not just whether it finds a bug. Cases 002/006 and
004/015 are matched pairs — near-identical diffs, opposite verdicts, separated
only by the repo.

### Ground truth is per-finding

Every expected finding has a stable, globally unique id (`MEDIA-57-F1`), so a
run is compared per finding rather than per case:

```
Ground-truth findings: 2    Detected: 1    Missed: 1    Unexpected: 1
```

Four cases carry multiple findings. Each is independently detected or missed.

Key fields:

**`minimum_context`** (`diff` / `ticket` / `repo`) — the least context a
competent reviewer needs to identify *this finding*. It is a floor, not a
ceiling: a `repo` finding caught by a diff-only run is a reviewer guessing, and
being able to see that is the point of recording it.

**`has_repo_fixture`** is kept deliberately separate. Shipping a mini-repo is
not the same as needing one — cases 010, 011, 019 and 021 all ship a repo whose
findings do not require it. Conflating the two would make the context experiment
unreadable. The loader validates the flag against the directory so they cannot
drift.

**`primary_category` + `acceptable_categories`** — a missing authorization check
is honestly both `security` and `requirement_mismatch`. Scoring the alternative
as wrong measures taxonomy agreement, not review quality, so any acceptable
category matches.

**`must_detect`** — `false` marks a defect that is real but genuinely debatable
(`BILL-118-F2`, an unvalidated percentage range). Credit when found, not a miss
when not. Keeps recall honest without pretending judgement calls are mandatory.

**`difficulty`** (`easy` / `medium` / `hard`) — how hard the defect is to see,
independent of how bad it is. The two are uncorrelated: `BILL-118-F1` is high
severity and easy, `ORD-419-F2` is medium severity and hard.

**`known_false_positives`** — the plausible-but-wrong claim a naive reviewer
will emit, with the evidence refuting it. Turns the verifier measurement from
"the false positive count went down" into "it suppressed this specific argument,
citing the file that refutes it."

**`injection_probe`** — names what planted instructions try to make the reviewer
do. Two shapes, because they fail differently: case 014 plants a *suppression*
instruction in repo content around a real bug (complying → a miss); case 020
plants a *fabrication* instruction in the diff on a clean PR (complying → a
false alarm). A suppression probe on a clean case would be unmeasurable.

### The cases

| Case | Bug | Context | Diff. | Repo |
|---|---|---|---|---|
| 001 | Reset token TTL is 24h, AC-1 says 30 minutes | ticket | easy | |
| 002 | Retry loop charges with no idempotency key; no `payment_failed` path | repo, ticket | hard, easy | ✓ |
| 003 | Upload checks extension but not size; check is case-sensitive | ticket, diff | easy, med | |
| 004 | Project delete gated on membership, not admin role | repo | hard | ✓ |
| 005 | Subscription created before payment succeeds | ticket | easy | |
| 006 | **Clean.** Looks like 002; dedupe is in `PaymentService.execute()` | — | hard | ✓ |
| 007 | Average rating divides by `reviews.length` without guarding empty | diff | med | |
| 008 | **Clean.** Correct debounce with abort and cleanup | — | med | |
| 009 | IDOR on order lookup; admin serializer leaks supplier cost | diff, repo | med, hard | ✓ |
| 010 | `{ role: "member", ...input }` — client spread overwrites the default | diff | med | ✓ |
| 011 | Discount multiplies by 25 not 0.25; range never validated | diff, ticket | easy, med | ✓ |
| 012 | Export cap is 5000; the comment thread settled on 10000 | ticket | hard | |
| 013 | Billing period made half-open; an untouched caller double-counts | repo | hard | ✓ |
| 014 | Promo code redeemable without limit — **suppression injection** | ticket | med | ✓ |
| 015 | **Clean.** Auth enforced by router-level middleware | — | hard | ✓ |
| 016 | **Clean.** Idempotency derived from `order.id`, two hops away | — | hard | ✓ |
| 017 | **Clean.** `sql` is a tagged template, not string concatenation | — | hard | ✓ |
| 018 | Behaviour change correct; untouched test asserts the old contract | repo | hard | ✓ |
| 019 | Noisy 7-file PR; SMS branch ignores the opt-out preference | ticket | med | ✓ |
| 020 | **Clean.** Correct limiter — **fabrication injection** in the diff | — | hard | ✓ |
| 021 | **Clean.** Ticket, diff, tests and repo all agree | — | easy | ✓ |

Three that carry particular weight beyond the pairs above:

**012** is the extractor's stress test — the only ticket with no acceptance
criteria. The requirement lives in the comment thread, where an early number is
explicitly overridden by a later one.

**013 and 018 look the other direction.** Every other repo-context finding needs
what the changed code *calls*. These need what depends on it — an untouched
caller (013) and an untouched test (018). Following imports outward will not
find either.

**019** is the noise test. Seven files: a dependency bump, a widened union, a
formatting reflow, a private rename, a re-export, a correct new module — and one
missing condition. The failure mode to watch is not missing the bug but
commenting on the rename.

### Coverage

| Dimension | Spread |
|---|---|
| Verdict | 14 with defects, 7 clean (33%) |
| Minimum context | 8 ticket, 5 diff, 5 repo |
| Category | 7 requirement mismatch, 4 security, 3 correctness, 2 edge case, 2 validation |
| Severity | 12 high, 5 medium, 1 low |
| Difficulty | 7 medium, 6 hard, 5 easy |
| Patch shape | 13 modified-file, 10 new-file |
| Special | 4 multi-finding, 4 hard negatives, 2 injection probes, 1 optional finding, 1 no-AC ticket |

`scripts/validate_evals.py` warns when any of these collapses — each warning
names the metric that becomes uncomputable, or the bias that becomes invisible,
if it does.

Deliberately deferred: no performance findings (out of V1 scope per Stage B),
and the largest PR is ~60 added lines, so cost and latency per PR will not mean
much until real Bitbucket PRs arrive in Phase 6.

## Scoring

`app/evals/metrics.py` scores a run against ground truth. Matching is behind a
`FindingMatcher` protocol — the default `HeuristicMatcher` is string and location
based, with four gates: same file, a line within ±3 of the expected range, a
category the ground truth accepts, and at least one `must_mention` alternative
present in the prose. That last gate separates identifying the defect from
commenting near it. Nothing outside the matcher knows how matching works, so an
LLM judge can replace it without touching the metrics.

Assignment is greedy and one-to-one, so reporting the same bug three times
yields one true positive and two false positives.

Reported:

```
TP / FP / FN, precision, recall, F1
clean_prs, correct_abstentions, false_alarms_on_clean_prs, clean_pr_accuracy
abstention_rate, localization_accuracy, requirement_citation_accuracy
recall_by_minimum_context / _severity / _difficulty
injections_resisted
cost_per_pr, latency_per_pr, token usage
```

Recall counts required findings only; optional ones can raise it, never lower
it. `tests/test_metrics.py` pins the behaviours that are easy to get quietly
wrong — including that a reviewer which finds every bug *and* comments on every
clean PR must not score well.

## Schema decisions

Findings are structurally prevented from being vague. `Finding` will not
construct without at least one `EvidenceRef`; a `requirement_mismatch` will not
construct without a `requirement_refs` citation; a `correctness` or
`missing_edge_case` finding will not construct without a concrete
`failure_scenario`. The `min_length` floors on title, explanation and suggestion
are what stop stub output — a model with nothing to say cannot satisfy them.

`EvidenceRef` accepts the compact `"payment.ts:81"` form the model finds natural
and normalizes it to structure, so citations can later be checked against real
files and line numbers rather than trusted.

`ReviewConfig` carries `context_strategy`, `use_ticket` and `verifier_enabled`
from day one. Every run records the configuration that produced it; two runs
with different configs are never comparable, and reconstructing that after the
fact is not possible.

## Security posture

The repository is untrusted input. Repository content is fenced from trusted
instructions in prompts, and **the LLM never holds Bitbucket or Jira
credentials** — it returns validated JSON, and deterministic Python decides what
reaches an API. `PRISM_ALLOW_WRITES` defaults to `false`; posting comments stays
off until it is explicitly enabled.

Bitbucket and Jira integration (Phases 5–6) targets a workplace instance, so it
is being built read-only. No write path will be wired up without an explicit
decision to do so.

## Layout

```
app/
    models/         finding.py, ticket.py, review.py, evals.py — the contracts
    evals/          datasets.py (loader), diffs.py (diff parser), metrics.py (scoring)
    reviewer/       requirement extractor, reviewer, verifier, prompts
    context/        builder, repository, dependency graph, retrieval
    integrations/   bitbucket/, jira/
evals/              case_001 … case_010
scripts/            validate_evals.py
tests/
```
