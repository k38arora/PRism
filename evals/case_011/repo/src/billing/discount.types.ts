export type DiscountType = "fixed" | "percentage";

export interface FixedDiscount {
  type: "fixed";
  amountCents: number;
}

export interface PercentageDiscount {
  type: "percentage";
  /** Whole percent, 1-100. 20 means 20% off. */
  percentOff: number;
}

export type Discount = FixedDiscount | PercentageDiscount;
