# NOTIF-31 — Add SMS as a notification channel

## Description
We only notify by email today. Support wants SMS for time-critical alerts like
failed payments and delivery exceptions, since email gets missed.

This PR also picks up some cleanup in the notifications package that had been
sitting in the backlog: a helper rename, a dependency bump and some formatting.

## Acceptance Criteria
- AC-1: A notification can be delivered over SMS when the user has a phone number on file.
- AC-2: A user who has opted out of a channel must not receive notifications on that channel.
- AC-3: A failure on one channel must not prevent delivery on the other.

## Comments
- legal-priya: The opt-out is a regulatory obligation, not a preference. It has to hold for every channel we add, including SMS.
