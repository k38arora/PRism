import { Router } from "express";

import { requireAuth } from "../http/middleware/requireAuth";
import { requireWorkspaceOwner } from "../http/middleware/requireWorkspaceOwner";

/**
 * Every admin route is mounted here.
 *
 * Both guards are router-level, so any route registered on adminRouter is
 * authenticated and ownership-checked before its handler runs. Handlers on
 * this router deliberately do not repeat the check.
 */
export const adminRouter = Router();

adminRouter.use(requireAuth);
adminRouter.use(requireWorkspaceOwner);
