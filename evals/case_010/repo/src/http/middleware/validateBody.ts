import type { NextFunction, Request, Response } from "express";
import type { ZodTypeAny } from "zod";

import { HttpError } from "../errors";

/**
 * Validates req.body against a zod schema before the handler runs.
 *
 * Note that req.body is left as the caller sent it — the parsed result is not
 * written back, so unknown properties survive into the handler.
 */
export function validateBody(schema: ZodTypeAny) {
  return (req: Request, _res: Response, next: NextFunction): void => {
    const parsed = schema.safeParse(req.body);
    if (!parsed.success) {
      throw new HttpError(400, parsed.error.issues[0]?.message ?? "Invalid request body");
    }
    next();
  };
}
