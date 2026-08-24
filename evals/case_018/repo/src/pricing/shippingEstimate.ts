import type { Shipment } from "./shipment.types";

import { carrierRate } from "./carrierRate";

/**
 * Estimates shipping cost in cents, rounded up to the next whole cent.
 */
export function estimateShippingCents(shipment: Shipment): number {
  const rate = carrierRate(shipment.carrier, shipment.zone);
  const billableWeight = Math.max(shipment.weightGrams, shipment.volumetricGrams);
  const exact = (billableWeight / 1000) * rate;

  return Math.ceil(exact);
}
