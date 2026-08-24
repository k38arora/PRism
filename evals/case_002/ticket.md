# BILL-91 — Automatically retry declined invoice charges

## Description
When a subscription renewal is declined we currently email the customer and leave
the invoice past due. Most declines are transient — insufficient funds that clear
a day later, issuer fraud checks that resolve themselves — so support has asked
for automatic retries before we escalate to a human.

Finance was burned by the March incident where a timed-out charge call was retried
and the customer was billed twice, so they want us to be explicit about safety here.

## Acceptance Criteria
- AC-1: A customer must never be charged more than once for the same invoice, including across retries.
- AC-2: A declined charge is retried up to 3 times with increasing backoff.
- AC-3: Once the retries are exhausted the invoice is marked payment_failed and the customer is notified.

## Comments
- finance-team: The March double billing cost us two chargebacks and one very unhappy enterprise customer. Whatever we build here has to be safe to run twice.
- dev-nikhil: Stripe supports idempotency keys on charge creation. We should be using them.
