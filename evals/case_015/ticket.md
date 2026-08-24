# ADMIN-91 — Endpoint to rotate a workspace's API key

## Description
Workspace owners need to be able to rotate their API key themselves when they
suspect it has leaked, instead of filing a support ticket and waiting.

## Acceptance Criteria
- AC-1: Only a workspace owner can rotate that workspace's API key.
- AC-2: The old key stops working immediately once rotation completes.
- AC-3: The new key is returned once and never retrievable again.

## Comments
- security-ravi: Standard admin route, so it picks up the usual guard from adminRouter. Nothing special needed in the handler itself.
