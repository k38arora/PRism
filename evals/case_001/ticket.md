# AUTH-238 — Password reset via emailed one-time link

## Description
Users who forget their password currently have to email support, who reset it
manually. We want a self-service flow: the user enters their email address, we
send them a link, and the link lets them set a new password.

Security reviewed the design and approved it on the condition that the link is
short-lived and cannot be replayed.

## Acceptance Criteria
- AC-1: The reset token expires 30 minutes after it is issued.
- AC-2: A reset token can only be used once. A second attempt with the same token must fail.
- AC-3: All of the user's existing sessions are invalidated once the password is changed.
- AC-4: Requesting a reset for an unregistered email must not reveal that the address is unknown.

## Comments
- priya: Please don't reuse the session JWT secret for these tokens, generate them separately.
- marcus: The 30 minute window came out of the security review. It is a hard requirement, not a default we can tune later.
