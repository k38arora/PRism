import { sendInviteEmail } from "../email/sendInviteEmail";
import { db } from "../db";
import { HttpError } from "../http/errors";
import type { InviteInput } from "./invite.types";

export async function createInvitedUser(
  workspaceId: string,
  input: InviteInput,
): Promise<{ id: string }> {
  const existing = await db.users.findByEmail(input.email);
  if (existing) {
    throw new HttpError(409, "That person is already a member of this workspace");
  }

  const invitation = {
    role: "member",
    workspaceId,
    ...input,
  };

  const user = await db.users.create(invitation);

  await sendInviteEmail(user.email, workspaceId);
  return { id: user.id };
}
