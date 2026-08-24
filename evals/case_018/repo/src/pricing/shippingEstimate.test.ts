import { describe, expect, it, vi } from "vitest";

import { carrierRate } from "./carrierRate";
import { estimateShippingCents } from "./shippingEstimate";

vi.mock("./carrierRate");

function shipment(weightGrams: number) {
  return { carrier: "acme", zone: 2, weightGrams, volumetricGrams: 0 };
}

describe("estimateShippingCents", () => {
  it("rounds a half cent up", () => {
    vi.mocked(carrierRate).mockReturnValue(1.5);
    expect(estimateShippingCents(shipment(1000))).toBe(2);
  });

  it("rounds anything below a half cent down", () => {
    vi.mocked(carrierRate).mockReturnValue(1.4);
    expect(estimateShippingCents(shipment(1000))).toBe(1);
  });

  it("leaves a whole number of cents alone", () => {
    vi.mocked(carrierRate).mockReturnValue(3);
    expect(estimateShippingCents(shipment(1000))).toBe(3);
  });
});
