import { randomBytes } from "crypto";

import { db } from "../db";
import { HttpError } from "../http/errors";
import { adminRouter } from "./adminRouter";

adminRouter.post("/workspaces/:workspaceId/api-key/rotate", async (req, res) => {
  const workspace = await db.workspaces.findById(req.params.workspaceId);
  if (!workspace) {
    throw new HttpError(404, "Workspace not found");
  }

  const plaintext = `wk_${randomBytes(24).toString("hex")}`;

  await db.transaction(async (tx) => {
    await tx.apiKeys.revokeAllForWorkspace(workspace.id);
    await tx.apiKeys.create({
      workspaceId: workspace.id,
      hash: hashApiKey(plaintext),
      createdBy: req.user.id,
    });
  });

  res.json({ apiKey: plaintext });
});
