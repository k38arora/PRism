# BILL-203 — Standardise billing periods on half-open ranges

## Description
We have three different conventions for date ranges in the billing code and the
inclusive end-of-month timestamps keep causing off-by-one-millisecond bugs at
period boundaries. Standardise on half-open ranges: start inclusive, end
exclusive.

## Acceptance Criteria
- AC-1: getBillingPeriod returns end as the exclusive upper bound, i.e. the first instant of the next period.
- AC-2: Every existing caller of getBillingPeriod is updated to the half-open convention.
- AC-3: No usage event is counted in two different billing periods.

## Comments
- dev-priya: Careful with anything using SQL BETWEEN — it's inclusive on both ends, so a half-open end value will overshoot by whatever the boundary row is.
