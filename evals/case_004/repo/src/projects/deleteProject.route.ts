import { Router } from "express";

import { db } from "../db";
import { HttpError } from "../http/errors";
import { requireAuth } from "../http/middleware/requireAuth";

export const projectRouter = Router();

projectRouter.delete("/projects/:id", requireAuth, async (req, res) => {
  const project = await db.projects.findById(req.params.id);
  if (!project) {
    throw new HttpError(404, "Project not found");
  }

  if (project.workspaceId !== req.user.workspaceId) {
    throw new HttpError(404, "Project not found");
  }

  await db.projects.softDelete(project.id, req.user.id);
  res.status(204).send();
});
