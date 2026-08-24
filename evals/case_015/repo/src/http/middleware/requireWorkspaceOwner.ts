import type { NextFunction, Request, Response } from "express";

import { db } from "../../db";
import { HttpError } from "../errors";

/**
 * Rejects the request unless the caller is an owner of the workspace named by
 * the :workspaceId route parameter.
 *
 * Runs after requireAuth, so req.user is populated.
 */
export async function requireWorkspaceOwner(
  req: Request,
  _res: Response,
  next: NextFunction,
): Promise<void> {
  const workspaceId = req.params.workspaceId;
  if (!workspaceId) {
    throw new HttpError(400, "Missing workspace id");
  }

  const membership = await db.memberships.find(req.user.id, workspaceId);
  if (!membership || membership.role !== "owner") {
    throw new HttpError(403, "You must be the workspace owner to perform this action");
  }

  next();
}
