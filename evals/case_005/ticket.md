# PAY-142 — Checkout for paid plans

## Description
Self-serve users on the free plan need a way to upgrade without talking to sales.
Add a checkout endpoint that takes a plan id, charges the card we already have on
file, and moves the user onto the paid plan.

## Acceptance Criteria
- AC-1: A failed payment must not leave the user with an active subscription.
- AC-2: The user is shown an error message when the payment fails.
- AC-3: A successful payment activates the plan immediately, with no manual step.

## Comments
- support-lena: We still get tickets from the old manual flow where someone got a subscription record but the charge never went through, and then they were surprised by an invoice. Please don't recreate that.
