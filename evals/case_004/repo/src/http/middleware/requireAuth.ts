import type { NextFunction, Request, Response } from "express";

import { HttpError } from "../errors";
import { verifySessionToken } from "../../auth/session";

/**
 * Authenticates the request and attaches the caller to req.user.
 *
 * This middleware answers "who is this?" only. Authorization — what the caller
 * is allowed to do — is the route handler's responsibility.
 */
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

  req.user = {
    id: session.userId,
    workspaceId: session.workspaceId,
    role: session.role,
  };

  next();
}
