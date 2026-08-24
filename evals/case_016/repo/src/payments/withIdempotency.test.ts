import { describe, expect, it, vi } from "vitest";

import { withIdempotency } from "./withIdempotency";

describe("withIdempotency", () => {
  it("runs the operation once per key and replays the recorded result", async () => {
    const operation = vi.fn().mockResolvedValue({ status: "succeeded", chargeId: "ch_1" });

    const first = await withIdempotency("order:ord_1", operation);
    const second = await withIdempotency("order:ord_1", operation);

    expect(operation).toHaveBeenCalledTimes(1);
    expect(second).toEqual(first);
  });
});
