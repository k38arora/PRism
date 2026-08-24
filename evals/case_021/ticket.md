# ACCT-64 — Let users change the email address on their account

## Description
Changing an account email currently requires support. Let users do it from
account settings, with a confirmation step so a typo or a hijacked session
cannot lock someone out of their own account.

## Acceptance Criteria
- AC-1: A change request sends a confirmation link to the NEW address and does not change anything yet.
- AC-2: The address only changes once the confirmation link is followed.
- AC-3: A notice is sent to the OLD address so the user can react if they did not request it.
- AC-4: A pending change expires after 24 hours.

## Comments
- security-ravi: Notifying the old address is the control that makes this safe against a stolen session. Please don't skip it.
