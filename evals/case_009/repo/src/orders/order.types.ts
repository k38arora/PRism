export interface OrderLineItem {
  sku: string;
  name: string;
  quantity: number;
  unitPriceCents: number;
  /** What we pay the supplier. Internal only. */
  supplierCostCents: number;
}

export interface Order {
  id: string;
  number: string;
  customerId: string;
  placedAt: Date;
  status: "pending" | "shipped" | "delivered" | "cancelled";
  totalCents: number;
  currency: string;
  lineItems: OrderLineItem[];
  shippingAddress: string;
  /** Fulfilment notes from the supplier. Internal only. */
  supplierNotes: string | null;
  /** Fraud model output, 0-100. Internal only. */
  internalRiskScore: number;
}
