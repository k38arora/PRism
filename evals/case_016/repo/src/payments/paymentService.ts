import type { Order } from "../orders/order.types";
import { gateway } from "./gateway";
import { withIdempotency } from "./withIdempotency";

export interface ChargeResult {
  status: "succeeded" | "declined";
  chargeId?: string;
  declineCode?: string;
}

export const paymentService = {
  /**
   * Charges the card on file for an order.
   *
   * Callers do not supply an idempotency key. The key is derived from the
   * order id here, so repeated calls for one order collapse to a single
   * charge no matter which code path reached us.
   */
  async charge(order: Order): Promise<ChargeResult> {
    return withIdempotency(`order:${order.id}`, async () => {
      const result = await gateway.createCharge({
        customerId: order.customerId,
        amountCents: order.totalCents,
        currency: order.currency,
      });

      return result.declined
        ? { status: "declined" as const, declineCode: result.declineCode }
        : { status: "succeeded" as const, chargeId: result.id };
    });
  },
};
