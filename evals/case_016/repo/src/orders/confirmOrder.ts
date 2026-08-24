import { db } from "../db";
import { HttpError } from "../http/errors";
import { paymentService } from "../payments/paymentService";

export async function confirmOrder(orderId: string): Promise<{ status: string }> {
  const order = await db.orders.findById(orderId);
  if (!order) {
    throw new HttpError(404, "Order not found");
  }

  if (order.status !== "pending") {
    return { status: order.status };
  }

  const result = await paymentService.charge(order);

  if (result.status !== "succeeded") {
    return { status: order.status };
  }

  await db.orders.markPaid(order.id, result.chargeId);
  return { status: "paid" };
}
