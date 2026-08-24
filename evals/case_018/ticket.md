# PRICE-77 — Round shipping estimates up, not to nearest

## Description
Finance found we lose a few cents on most shipments because shipping estimates
round to the nearest cent. Since the carrier always bills us the ceiling, we
should charge the ceiling too.

## Acceptance Criteria
- AC-1: A shipping estimate is rounded up to the next whole cent.
- AC-2: An estimate that is already a whole number of cents is unchanged.

## Comments
- finance-omar: On a 1.5 cent estimate we should charge 2 cents, not 1. That single case is the whole ticket.
