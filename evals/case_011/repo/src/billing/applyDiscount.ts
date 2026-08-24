import type { Discount } from "./discount.types";

/**
 * Applies a discount to an invoice subtotal.
 *
 * Returns the discounted subtotal in cents, never below zero.
 */
export function applyDiscount(subtotalCents: number, discount: Discount): number {
  if (discount.type === "fixed") {
    return Math.max(0, subtotalCents - discount.amountCents);
  }

  if (discount.type === "percentage") {
    return Math.max(0, subtotalCents - subtotalCents * discount.percentOff);
  }

  throw new Error(`Unsupported discount type: ${discount.type}`);
}
