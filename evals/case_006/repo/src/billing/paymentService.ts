import { db } from "../db";
import { logger } from "../logger";
import { paymentGateway } from "./paymentGateway";

export interface ExecuteRequest {
  attemptId: string;
  userId: string;
  amountCents: number;
  paymentMethodId: string;
}

export interface PaymentResult {
  status: "succeeded" | "declined";
  chargeId?: string;
  declineCode?: string;
}

export const paymentService = {
  /**
   * Executes a payment attempt exactly once.
   *
   * Safe to call repeatedly for the same attemptId: an attempt that has already
   * succeeded returns its existing charge without touching the gateway, and the
   * gateway call itself is keyed on the attempt id so a request that succeeded
   * but timed out on our side cannot be charged a second time.
   */
  async execute(request: ExecuteRequest): Promise<PaymentResult> {
    const attempt = await db.paymentAttempts.findById(request.attemptId);

    if (attempt?.status === "succeeded") {
      logger.info("payment attempt already succeeded, returning existing charge", {
        attemptId: request.attemptId,
      });
      return { status: "succeeded", chargeId: attempt.chargeId };
    }

    const result = await paymentGateway.charge({
      customerId: request.userId,
      amountCents: request.amountCents,
      currency: "usd",
      paymentMethodId: request.paymentMethodId,
      idempotencyKey: `retry_${request.attemptId}`,
    });

    if (result.status === "succeeded") {
      await db.paymentAttempts.markSucceeded(request.attemptId, result.chargeId);
      return { status: "succeeded", chargeId: result.chargeId };
    }

    await db.paymentAttempts.markFailed(request.attemptId, result.declineCode);
    return { status: "declined", declineCode: result.declineCode };
  },
};
