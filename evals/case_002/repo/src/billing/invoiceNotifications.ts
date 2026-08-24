import { db } from "../db";
import { sendEmail } from "../email/sendEmail";

export async function notifyPaymentFailed(invoiceId: string): Promise<void> {
  const invoice = await db.invoices.findById(invoiceId);
  if (!invoice) {
    return;
  }

  const customer = await db.customers.findById(invoice.customerId);
  await sendEmail(
    customer.email,
    "We couldn't process your payment",
    `Invoice ${invoice.number} for ${formatAmount(invoice)} could not be charged.`,
  );
}

function formatAmount(invoice: { amountCents: number; currency: string }): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: invoice.currency,
  }).format(invoice.amountCents / 100);
}
