# CAT-204 — Show average rating on product cards

## Description
Product cards in the catalogue grid currently show only the price. Merchandising
wants the average customer rating on the card so shoppers can compare at a glance.

## Acceptance Criteria
- AC-1: The card shows the average rating to one decimal place, out of 5.
- AC-2: A product with no reviews shows "No reviews yet" instead of a rating.

## Comments
- merch-anita: About a third of the catalogue is new stock with zero reviews, so the empty state is not an edge case, it's most of page two.
