# PAY-88 — Let users retry a failed payment from the billing page

## Description
When a charge fails the billing page shows the failed attempt but offers no way to
try again, so users email support and we run it manually. Add a Retry button that
re-runs the attempt against the same payment method.

## Acceptance Criteria
- AC-1: Retrying a payment must not result in a duplicate charge.
- AC-2: Only the user who owns a payment attempt can retry it.
- AC-3: Only attempts in the failed state can be retried.

## Comments
- dev-nikhil: The dedupe logic already lives in PaymentService.execute, this endpoint should just call it.
