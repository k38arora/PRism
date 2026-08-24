import { db } from "../db";
import { getBillingPeriod } from "./dateRange";

export interface UsageReport {
  customerId: string;
  period: string;
  totalUnits: number;
  eventCount: number;
}

export async function generateUsageReport(
  customerId: string,
  year: number,
  month: number,
): Promise<UsageReport> {
  const { start, end } = getBillingPeriod(year, month);

  // findBetween issues `WHERE occurred_at BETWEEN $start AND $end`, which is
  // inclusive on both ends in Postgres.
  const events = await db.usageEvents.findBetween(customerId, start, end);

  return {
    customerId,
    period: `${year}-${String(month).padStart(2, "0")}`,
    totalUnits: events.reduce((sum, event) => sum + event.units, 0),
    eventCount: events.length,
  };
}
