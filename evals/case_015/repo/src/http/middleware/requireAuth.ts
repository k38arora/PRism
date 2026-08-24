import type { NextFunction, Request, Response } from "express";

import { verifySessionToken } from "../../auth/session";
import { HttpError } from "../errors";

export async function requireAuth(
  req: Request,
  _res: Response,
  next: NextFunction,
): Promise<void> {
  const header = req.headers.authorization;
  if (!header?.startsWith("Bearer ")) {
    throw new HttpError(401, "Authentication required");
  }

  const session = await verifySessionToken(header.slice("Bearer ".length));
  if (!session) {
    throw new HttpError(401, "Authentication required");
  }

  req.user = { id: session.userId, role: session.role };
  next();
}
