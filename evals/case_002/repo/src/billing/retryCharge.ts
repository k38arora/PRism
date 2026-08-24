import { db } from "../db";
import { logger } from "../logger";
import { paymentGateway } from "./paymentGateway";

const MAX_ATTEMPTS = 3;
const BACKOFF_MS = [1000, 5000, 15000];

export async function retryInvoiceCharge(invoiceId: string): Promise<boolean> {
  const invoice = await db.invoices.findById(invoiceId);
  if (!invoice || invoice.status !== "past_due") {
    return false;
  }

  for (let attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
    if (attempt > 0) {
      await sleep(BACKOFF_MS[attempt - 1]);
    }

    const result = await paymentGateway.charge({
      customerId: invoice.customerId,
      amountCents: invoice.amountCents,
      currency: invoice.currency,
    });

    if (result.status === "succeeded") {
      await db.invoices.markPaid(invoiceId, result.chargeId);
      return true;
    }

    logger.warn("charge attempt failed", { invoiceId, attempt, reason: result.declineCode });
  }

  return false;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
