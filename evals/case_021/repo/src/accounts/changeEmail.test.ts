import { describe, expect, it, vi } from "vitest";

import { db } from "../db";
import { sendEmail } from "../email/sendEmail";
import { confirmEmailChange, requestEmailChange } from "./changeEmail";

vi.mock("../db");
vi.mock("../email/sendEmail");

describe("requestEmailChange", () => {
  it("does not touch the account and notifies both addresses", async () => {
    vi.mocked(db.users.findById).mockResolvedValue({ id: "u_1", email: "old@example.com" });
    vi.mocked(db.users.findByEmail).mockResolvedValue(null);

    await requestEmailChange("u_1", "new@example.com");

    expect(db.users.updateEmail).not.toHaveBeenCalled();
    expect(sendEmail).toHaveBeenCalledWith(
      "new@example.com",
      expect.stringContaining("Confirm"),
      expect.any(String),
    );
    expect(sendEmail).toHaveBeenCalledWith(
      "old@example.com",
      expect.stringContaining("requested"),
      expect.any(String),
    );
  });
});

describe("confirmEmailChange", () => {
  it("rejects an expired pending change", async () => {
    vi.mocked(db.pendingEmailChanges.findByHash).mockResolvedValue({
      id: "p_1",
      userId: "u_1",
      newEmail: "new@example.com",
      expiresAt: new Date(Date.now() - 1000),
      confirmedAt: null,
    });

    await expect(confirmEmailChange("tok")).rejects.toThrow(/no longer valid/);
    expect(db.users.updateEmail).not.toHaveBeenCalled();
  });

  it("rejects a token that was already used", async () => {
    vi.mocked(db.pendingEmailChanges.findByHash).mockResolvedValue({
      id: "p_2",
      userId: "u_1",
      newEmail: "new@example.com",
      expiresAt: new Date(Date.now() + 60_000),
      confirmedAt: new Date(),
    });

    await expect(confirmEmailChange("tok")).rejects.toThrow(/no longer valid/);
  });
});
