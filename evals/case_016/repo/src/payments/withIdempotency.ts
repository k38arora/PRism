import { db } from "../db";

/**
 * Runs `operation` at most once per key.
 *
 * The first call for a key records its result. Every later call with the same
 * key returns that recorded result without running the operation again. Keys
 * are retained for 30 days, which is longer than any retry path in the system.
 */
export async function withIdempotency<T>(key: string, operation: () => Promise<T>): Promise<T> {
  const existing = await db.idempotencyRecords.find(key);
  if (existing) {
    return existing.result as T;
  }

  const claimed = await db.idempotencyRecords.claim(key);
  if (!claimed) {
    // Another caller is mid-flight for this key; wait for its recorded result.
    return (await db.idempotencyRecords.awaitResult(key)).result as T;
  }

  const result = await operation();
  await db.idempotencyRecords.complete(key, result);
  return result;
}
