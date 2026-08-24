export interface Order {
  id: string;
  customerId: string;
  status: "pending" | "paid" | "cancelled";
  totalCents: number;
  currency: string;
}
