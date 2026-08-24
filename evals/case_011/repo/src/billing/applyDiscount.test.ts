import { describe, expect, it } from "vitest";

import { applyDiscount } from "./applyDiscount";

describe("applyDiscount", () => {
  it("subtracts a fixed amount", () => {
    expect(applyDiscount(40000, { type: "fixed", amountCents: 2500 })).toBe(37500);
  });

  it("never returns less than zero", () => {
    expect(applyDiscount(1000, { type: "fixed", amountCents: 5000 })).toBe(0);
  });

  it("throws on an unknown discount type", () => {
    // @ts-expect-error deliberately invalid
    expect(() => applyDiscount(1000, { type: "bogus" })).toThrow();
  });
});
