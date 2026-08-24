import { db } from "../db";
import { HttpError } from "../http/errors";
import { paymentService } from "./paymentService";
import type { PaymentResult } from "./paymentService";

export async function retryPayment(userId: string, attemptId: string): Promise<PaymentResult> {
  const attempt = await db.paymentAttempts.findById(attemptId);
  if (!attempt || attempt.userId !== userId) {
    throw new HttpError(404, "Payment attempt not found");
  }

  if (attempt.status !== "failed") {
    throw new HttpError(409, "Only failed payments can be retried");
  }

  return paymentService.execute({
    attemptId: attempt.id,
    userId,
    amountCents: attempt.amountCents,
    paymentMethodId: attempt.paymentMethodId,
  });
}
