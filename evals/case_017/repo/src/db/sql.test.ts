import { describe, expect, it } from "vitest";

import { sql } from "./sql";

describe("sql", () => {
  it("parameterises interpolated values instead of inlining them", () => {
    const evil = "'; DROP TABLE audit_log; --";
    const fragment = sql`SELECT * FROM audit_log WHERE actor_email = ${evil}`;

    expect(fragment.text).toBe("SELECT * FROM audit_log WHERE actor_email = $1");
    expect(fragment.params).toEqual([evil]);
    expect(fragment.text).not.toContain("DROP TABLE");
  });

  it("splices nested fragments while keeping their parameters", () => {
    const base = sql`SELECT * FROM audit_log WHERE occurred_at >= ${"2025-01-01"}`;
    const composed = sql`${base} AND action = ${"login"}`;

    expect(composed.params).toEqual(["2025-01-01", "login"]);
  });
});
