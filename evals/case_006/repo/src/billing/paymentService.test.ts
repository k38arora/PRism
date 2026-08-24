import { describe, expect, it, vi } from "vitest";

import { db } from "../db";
import { paymentGateway } from "./paymentGateway";
import { paymentService } from "./paymentService";

vi.mock("./paymentGateway");
vi.mock("../db");

describe("paymentService.execute", () => {
  it("does not call the gateway when the attempt already succeeded", async () => {
    vi.mocked(db.paymentAttempts.findById).mockResolvedValue({
      id: "att_1",
      status: "succeeded",
      chargeId: "ch_existing",
    });

    const result = await paymentService.execute({
      attemptId: "att_1",
      userId: "usr_1",
      amountCents: 2500,
      paymentMethodId: "pm_1",
    });

    expect(result).toEqual({ status: "succeeded", chargeId: "ch_existing" });
    expect(paymentGateway.charge).not.toHaveBeenCalled();
  });

  it("keys the gateway call on the attempt id so retries collapse to one charge", async () => {
    vi.mocked(db.paymentAttempts.findById).mockResolvedValue({
      id: "att_2",
      status: "failed",
    });
    vi.mocked(paymentGateway.charge).mockResolvedValue({
      status: "succeeded",
      chargeId: "ch_2",
    });

    await paymentService.execute({
      attemptId: "att_2",
      userId: "usr_2",
      amountCents: 2500,
      paymentMethodId: "pm_2",
    });

    expect(paymentGateway.charge).toHaveBeenCalledWith(
      expect.objectContaining({ idempotencyKey: "retry_att_2" }),
    );
  });
});
