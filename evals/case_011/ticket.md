# BILL-118 — Percentage discounts on invoices

## Description
Sales can currently only attach fixed-amount discounts ("$25 off"), so every
percentage deal they negotiate has to be converted by hand into a dollar figure
per invoice. Add native percentage support.

## Acceptance Criteria
- AC-1: An invoice can carry a percentage discount as well as a fixed-amount one.
- AC-2: Percentages are stored as whole numbers between 1 and 100, where 20 means 20% off.
- AC-3: A discount can never take an invoice below zero.

## Comments
- sales-ops: Most of our deals are 10, 15 or 20 percent. A 25 percent discount on a $400 invoice should come out at $300.
