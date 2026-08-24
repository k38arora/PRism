# SEARCH-140 — Filter the audit log by actor and action

## Description
Compliance needs to pull the audit log for a specific person and action type
when investigating an incident. Today the only filter is a date range.

## Acceptance Criteria
- AC-1: The audit log can be filtered by actor email and by action type.
- AC-2: Filters are optional and combine with the existing date range.
- AC-3: Filter values supplied by the caller cannot alter the structure of the query.

## Comments
- dba-dana: Use the sql template helper like the rest of the query layer, don't hand-build strings.
