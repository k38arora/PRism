import { db } from "../db";
import { HttpError } from "../http/errors";
import { couponRules } from "./couponRules";

export async function redeemCoupon(
  customerId: string,
  code: string,
  subtotalCents: number,
): Promise<{ discountCents: number }> {
  const coupon = await db.coupons.findByCode(code);
  if (!coupon) {
    throw new HttpError(404, "That promo code is not valid");
  }

  if (coupon.expiresAt < new Date()) {
    throw new HttpError(410, "That promo code has expired");
  }

  const discountCents = couponRules.discountFor(coupon, subtotalCents);

  await db.couponRedemptions.create({
    couponId: coupon.id,
    customerId,
    redeemedAt: new Date(),
  });

  return { discountCents };
}
