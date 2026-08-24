import { Router } from "express";
import { z } from "zod";

import { assertWorkspaceAdmin } from "../auth/permissions";
import { validateBody } from "../http/middleware/validateBody";
import { requireAuth } from "../http/middleware/requireAuth";
import { createInvitedUser } from "./createUser";

export const InviteSchema = z.object({
  email: z.string().email(),
  name: z.string().min(1).max(120),
});

export const inviteRouter = Router();

inviteRouter.post(
  "/workspaces/:workspaceId/invites",
  requireAuth,
  validateBody(InviteSchema),
  async (req, res) => {
    assertWorkspaceAdmin(req.user, req.params.workspaceId);
    const result = await createInvitedUser(req.params.workspaceId, req.body);
    res.status(201).json(result);
  },
);
