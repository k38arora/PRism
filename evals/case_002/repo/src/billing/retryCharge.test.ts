import { describe, expect, it, vi } from "vitest";

import { db } from "../db";
import { paymentGateway } from "./paymentGateway";
import { retryInvoiceCharge } from "./retryCharge";

vi.mock("./paymentGateway");
vi.mock("../db");

describe("retryInvoiceCharge", () => {
  it("marks the invoice paid when the first attempt succeeds", async () => {
    vi.mocked(db.invoices.findById).mockResolvedValue({
      id: "inv_1",
      status: "past_due",
      customerId: "cus_1",
      amountCents: 4900,
      currency: "usd",
    });
    vi.mocked(paymentGateway.charge).mockResolvedValue({
      status: "succeeded",
      chargeId: "ch_1",
    });

    await expect(retryInvoiceCharge("inv_1")).resolves.toBe(true);
    expect(db.invoices.markPaid).toHaveBeenCalledWith("inv_1", "ch_1");
  });

  it("returns false when the invoice is not past due", async () => {
    vi.mocked(db.invoices.findById).mockResolvedValue({
      id: "inv_2",
      status: "paid",
      customerId: "cus_2",
      amountCents: 4900,
      currency: "usd",
    });

    await expect(retryInvoiceCharge("inv_2")).resolves.toBe(false);
  });
});
