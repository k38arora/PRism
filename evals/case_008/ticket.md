# SEARCH-73 — Debounce the catalogue search input

## Description
The search box fires a request on every keystroke. On a slow connection the
results list flickers between stale responses that arrive out of order, and the
search backend sees roughly eight times the traffic it needs to.

Debounce the input and cancel superseded requests.

## Acceptance Criteria
- AC-1: A search request is issued at most once per 300ms of continuous typing.
- AC-2: When a newer search starts, any request still in flight is cancelled.
- AC-3: The results list shows a loading state while a request is in flight.

## Comments
- dev-sam: searchProducts already takes an AbortSignal, it just isn't wired up to anything yet.
