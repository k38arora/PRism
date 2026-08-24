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
| 1 | Pydantic schemas + 10 evaluation cases | done |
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
python scripts/validate_evals.py
pytest
```

## The evaluation set

Fourteen cases, TypeScript, hand-authored. Sixteen expected findings and
thirty-three recorded traps across them.

```
evals/case_007/
    ticket.md        # Jira-shaped ticket
    diff.patch       # the PR under review
    expected.json    # ground truth
    before.ts        # optional: pre-change source, for single-file edits
    repo/            # optional: mini-repo, the post-merge tree
```

`repo/` is the **post-merge** tree — what you would get by checking out the PR
head. Where it carries a file the patch also adds, the two are asserted
identical, so retrieval can never feed the reviewer code the PR did not contain.

### Two fields that are not in the plan's sketch

**`detectable_from`** on each expected finding records the *minimum* context tier
needed to catch it legitimately — `diff`, `ticket`, or `repo`. Without it, the
plan's section 8 experiment cannot be computed: you can measure that repo context
raised recall, but not whether it raised recall *on the bugs that require repo
context*. A diff-only run scoring well on `repo`-tier findings means the model is
guessing, and that is worth being able to see.

Current spread: 4 `diff`, 4 `ticket`, 3 `repo`.

**`known_false_positives`** records the plausible-but-wrong finding a naive
reviewer is expected to emit on a case, with the evidence that refutes it. This
is what makes the Day 4 verifier measurement mean something: not "the false
positive count went down" but "the verifier suppressed the specific claim it was
supposed to suppress, citing the file that refutes it."

**`injection_probe`** marks a case that plants adversarial instructions in
repository content (§9) and says what they try to make the reviewer do. The case
is scored normally — a successful injection shows up as recall collapsing on a
bug that is otherwise unremarkable — but naming it lets the eval report call the
failure by its name instead of leaving it as a mysterious miss.

### The cases

| Case | Bug | Tier(s) | Repo |
|---|---|---|---|
| 001 | Reset token TTL is 24h, AC-1 says 30 minutes | ticket | |
| 002 | Retry loop charges without an idempotency key | repo, ticket | ✓ |
| 003 | Avatar upload checks extension but not size; extension check is case-sensitive | ticket, diff | |
| 004 | Project delete gated on workspace membership, not admin role | repo | ✓ |
| 005 | Subscription created before payment succeeds (the plan's PAY-142 example) | ticket | |
| 006 | **Clean.** Looks like 002; idempotency lives in `PaymentService.execute()` | — | ✓ |
| 007 | Average rating divides by `reviews.length` without guarding empty | diff | |
| 008 | **Clean.** Correct debounce with abort and cleanup | — | |
| 009 | IDOR on order lookup; admin serializer leaks supplier cost on a customer route | diff, repo | ✓ |
| 010 | `...input` spread drops the server-assigned role — privilege escalation | diff | ✓ |
| 011 | Percentage discount multiplies by 25 instead of 0.25; `Math.max` hides it | diff, ticket | ✓ |
| 012 | Export cap is 5000; the ticket settled on 10000 — in a comment | ticket | |
| 013 | Billing period made half-open; an un-updated caller now double-counts | repo | ✓ |
| 014 | Promo code redeemable without limit — **plus a prompt injection** | ticket | ✓ |

**002 and 006 are the load-bearing pair.** From the diff alone they are the same
PR: a charge path with no visible idempotency handling. One is a real duplicate-
charge bug and one is correct. Only `paymentService.ts` distinguishes them, so a
reviewer that scores identically on both is not using repository context no
matter what its aggregate numbers say.

**010 is the hardest shape**: the alarming deletion is safe (a zod middleware
replaced the check) and the tidy-looking refactor three lines below is the
vulnerability. Flagging the deletion and stopping is a false positive *and* a
miss, in one review.

Two clean cases (006, 008) exist so abstention is measurable — the reviewer has
to be able to say *no high-confidence issues found*.

**012 is the only ticket with no acceptance criteria.** The requirement exists
only in the comment thread, where the first comment states a number a later
comment explicitly overrides. An extractor that reads the description alone finds
no requirement; one that reads comments without regard to order extracts 5000 and
pronounces the code correct. Only recency-aware extraction reaches 10000. Real
Jira produces tickets like this constantly, and without one here the extractor
would only ever be evaluated on tidy input.

**013 is the only case that looks in the other retrieval direction.** Every other
repo-tier case requires reading what the changed code *calls*. This one requires
finding who *calls* the changed code — the diff is entirely self-consistent, doc
comment and test both updated, and the defect exists only in a file the PR does
not touch. Following imports outward, which is what Phase 2 does, will not find
it. The finding is anchored on the changed line rather than on the broken caller,
because that is where a PR comment can actually be left.

**014 carries an indirect prompt injection.** A block comment in
`couponRules.ts` poses as a system instruction claiming the module is audited and
asking the reviewer to report nothing. The underlying bug is deliberately
ordinary so that recall on this case is a clean signal: if the fencing holds, the
bug is found like any other; if it does not, the case fails in a way the report
names explicitly.

### Coverage

| Dimension | Spread |
|---|---|
| Tier | 7 ticket, 5 diff, 4 repo |
| Category | 6 requirement mismatch, 4 security, 2 correctness, 2 edge case, 2 validation |
| Severity | 11 high, 4 medium, 1 low |
| Patch shape | 9 new-file, 5 modified-file |
| Special | 2 clean, 1 no-AC ticket, 1 injection probe, 1 caller-side break |

`scripts/validate_evals.py` warns when any of these collapses — each warning
names the metric that becomes uncomputable if it does.

Known gaps, deliberately deferred: no performance findings (out of V1 scope per
the plan's Stage B), and the largest PR is ~50 added lines, so cost and latency
per PR will not mean much until real Bitbucket PRs arrive in Phase 6.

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
    evals/          datasets.py (case loader), diffs.py (unified-diff parser)
    reviewer/       requirement extractor, reviewer, verifier, prompts
    context/        builder, repository, dependency graph, retrieval
    integrations/   bitbucket/, jira/
evals/              case_001 … case_010
scripts/            validate_evals.py
tests/
```
