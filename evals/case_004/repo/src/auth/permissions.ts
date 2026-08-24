import { HttpError } from "../http/errors";

export type WorkspaceRole = "admin" | "member" | "guest";

export interface Principal {
  id: string;
  workspaceId: string;
  role: WorkspaceRole;
}

/** Throws 403 unless the principal is an admin of the given workspace. */
export function assertWorkspaceAdmin(principal: Principal, workspaceId: string): void {
  if (principal.workspaceId !== workspaceId || principal.role !== "admin") {
    throw new HttpError(403, "You must be a workspace admin to perform this action");
  }
}

export function isWorkspaceMember(principal: Principal, workspaceId: string): boolean {
  return principal.workspaceId === workspaceId;
}
