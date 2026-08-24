/**
 * Returns the billing period for the given month as a half-open range.
 *
 * start is inclusive, end is exclusive: [start, end).
 */
export function getBillingPeriod(year: number, month: number): { start: Date; end: Date } {
  const start = new Date(Date.UTC(year, month - 1, 1));
  const end = new Date(Date.UTC(year, month, 1));
  return { start, end };
}
