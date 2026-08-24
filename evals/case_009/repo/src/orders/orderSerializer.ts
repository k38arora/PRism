import type { Order } from "./order.types";

/**
 * Serializes an order for the internal admin console.
 *
 * Includes margin and risk fields that operations needs when investigating a
 * dispute. Not intended for customer-facing responses.
 */
export function serializeOrder(order: Order) {
  return {
    id: order.id,
    number: order.number,
    placedAt: order.placedAt.toISOString(),
    status: order.status,
    totalCents: order.totalCents,
    currency: order.currency,
    lineItems: order.lineItems.map((item) => ({
      sku: item.sku,
      name: item.name,
      quantity: item.quantity,
      unitPriceCents: item.unitPriceCents,
      supplierCostCents: item.supplierCostCents,
    })),
    shippingAddress: order.shippingAddress,
    supplierNotes: order.supplierNotes,
    internalRiskScore: order.internalRiskScore,
  };
}
