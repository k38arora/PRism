import Stripe from "stripe";

import { config } from "../config";

const stripe = new Stripe(config.stripeSecretKey, { apiVersion: "2024-06-20" });

export interface ChargeRequest {
  customerId: string;
  amountCents: number;
  currency: string;
  /** Forwarded to Stripe as the idempotency key when present. */
  idempotencyKey?: string;
}

export interface ChargeResult {
  status: "succeeded" | "declined" | "error";
  chargeId?: string;
  declineCode?: string;
}

export const paymentGateway = {
  async charge(request: ChargeRequest): Promise<ChargeResult> {
    try {
      const charge = await stripe.charges.create(
        {
          customer: request.customerId,
          amount: request.amountCents,
          currency: request.currency,
        },
        request.idempotencyKey ? { idempotencyKey: request.idempotencyKey } : undefined,
      );
      return { status: "succeeded", chargeId: charge.id };
    } catch (err) {
      if (err instanceof Stripe.errors.StripeCardError) {
        return { status: "declined", declineCode: err.code };
      }
      return { status: "error" };
    }
  },
};
