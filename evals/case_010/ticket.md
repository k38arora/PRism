# USER-152 — Self-serve team invitations

## Description
Workspace admins currently ask support to add teammates. Add an invite endpoint
they can drive themselves from the members page.

We are also moving request validation onto a shared zod middleware in this PR,
so hand-rolled field checks inside handlers should come out as they are replaced.

## Acceptance Criteria
- AC-1: An invited user is created with the member role.
- AC-2: An invitation requires a syntactically valid email address.
- AC-3: Inviting an email that already belongs to a workspace member returns HTTP 409.

## Comments
- dev-tom: The zod schema on the route covers AC-2 now, so the inline email check in createInvitedUser is dead weight, removing it.
- security-ravi: Whatever shape we accept from the client, please keep the role server-assigned. Self-serve invites should never be able to mint an admin.
