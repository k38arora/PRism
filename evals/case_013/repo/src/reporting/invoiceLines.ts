import { db } from "../db";
import { getBillingPeriod } from "./dateRange";

/**
 * Already migrated to the half-open convention in an earlier PR: this caller
 * asks for events in [start, end), so the new end value is correct for it.
 */
export async function buildInvoiceLines(customerId: string, year: number, month: number) {
  const { start, end } = getBillingPeriod(year, month);
  const events = await db.usageEvents.findInHalfOpenRange(customerId, start, end);

  return events.map((event) => ({
    sku: event.sku,
    units: event.units,
    occurredAt: event.occurredAt,
  }));
}
