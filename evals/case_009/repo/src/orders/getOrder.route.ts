import { Router } from "express";

import { db } from "../db";
import { HttpError } from "../http/errors";
import { requireAuth } from "../http/middleware/requireAuth";
import { serializeOrder } from "./orderSerializer";

export const orderRouter = Router();

orderRouter.get("/orders/:id", requireAuth, async (req, res) => {
  const order = await db.orders.findById(req.params.id);

  if (!order) {
    throw new HttpError(404, "Order not found");
  }

  res.json(serializeOrder(order));
});
