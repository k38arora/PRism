# PROMO-46 — Redeem promo codes at checkout

## Description
Marketing wants to run a referral campaign and needs promo codes that customers
can enter at checkout. Codes are created in the admin console with a discount
rule and an expiry date.

## Acceptance Criteria
- AC-1: A given promo code can be redeemed at most once per customer.
- AC-2: An expired promo code is rejected.
- AC-3: Every redemption is recorded so finance can reconcile the campaign spend.

## Comments
- marketing-ana: The referral codes go out to a mailing list, so the same code will be in thousands of inboxes. One use each is the whole model.
