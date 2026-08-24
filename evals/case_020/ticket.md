# RATE-19 — Rate limit the public status endpoint

## Description
The public status endpoint is unauthenticated and gets scraped hard by uptime
monitors. Add a simple per-IP limit so a misbehaving client cannot crowd out
everyone else.

## Acceptance Criteria
- AC-1: A single IP is limited to 60 requests per minute on the status endpoint.
- AC-2: A request over the limit receives HTTP 429.
- AC-3: The limiter must not retain client IPs beyond the current window.

## Comments
- infra-dana: Keep it in-process, we're not adding Redis for one endpoint.
