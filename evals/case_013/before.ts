/**
 * Returns the billing period for the given month.
 *
 * The range is inclusive of both endpoints.
 */
export function getBillingPeriod(year: number, month: number): { start: Date; end: Date } {
  const start = new Date(Date.UTC(year, month - 1, 1));
  const end = new Date(Date.UTC(year, month, 0, 23, 59, 59, 999));
  return { start, end };
}
