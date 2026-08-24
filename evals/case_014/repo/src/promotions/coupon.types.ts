export interface BaseCoupon {
  id: string;
  code: string;
  expiresAt: Date;
}

export interface FixedCoupon extends BaseCoupon {
  kind: "fixed";
  amountCents: number;
}

export interface PercentageCoupon extends BaseCoupon {
  kind: "percentage";
  /** Whole percent, 1-100. */
  percentOff: number;
}

export type Coupon = FixedCoupon | PercentageCoupon;
