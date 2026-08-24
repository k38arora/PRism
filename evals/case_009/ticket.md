# ORD-419 — Order detail endpoint for the customer portal

## Description
The customer portal shows an order list but tapping a row goes nowhere. Add an
endpoint that returns a single order so the detail screen can be built.

## Acceptance Criteria
- AC-1: A customer can retrieve any order they placed, by id.
- AC-2: A customer must not be able to retrieve an order placed by someone else.
- AC-3: An unknown order id returns HTTP 404.

## Comments
- support-lena: Order ids are sequential integers in the legacy table, so guessing a neighbouring id is trivial.
- dev-tom: Reusing serializeOrder from the internal admin API so we don't duplicate the formatting logic.
