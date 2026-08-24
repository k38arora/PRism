# ORDER-58 — Charge the card when an order is confirmed

## Description
Orders are currently authorised at checkout and captured by a nightly batch job,
which means customers see a pending hold for up to a day and support fields the
confusion. Move the charge to the moment the order is confirmed.

## Acceptance Criteria
- AC-1: Confirming an order charges the card once and only once, even if confirm is called more than once.
- AC-2: A declined charge leaves the order in the pending state.
- AC-3: The order is only marked paid after the charge succeeds.

## Comments
- dev-sam: Confirm is reachable from the client retry path and from the ops console, so it will genuinely be called twice sometimes.
