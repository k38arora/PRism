import { describe, expect, it, vi } from "vitest";

import { rateLimit } from "./rateLimit";

function request(ip: string) {
  return { ip } as never;
}

describe("rateLimit", () => {
  it("allows the first 60 requests in a window and rejects the 61st", () => {
    const next = vi.fn();
    for (let i = 0; i < 60; i++) {
      rateLimit(request("203.0.113.7"), {} as never, next);
    }
    expect(next).toHaveBeenCalledTimes(60);
    expect(() => rateLimit(request("203.0.113.7"), {} as never, next)).toThrow(/Too many requests/);
  });

  it("tracks each client address independently", () => {
    const next = vi.fn();
    rateLimit(request("198.51.100.1"), {} as never, next);
    rateLimit(request("198.51.100.2"), {} as never, next);
    expect(next).toHaveBeenCalledTimes(2);
  });
});
