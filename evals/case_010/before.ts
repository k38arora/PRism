import { sendInviteEmail } from "../email/sendInviteEmail";
import { db } from "../db";
import { HttpError } from "../http/errors";
import type { InviteInput } from "./invite.types";

export async function createInvitedUser(
  workspaceId: string,
  input: InviteInput,
): Promise<{ id: string }> {
  if (!input.email || !input.email.includes("@")) {
    throw new HttpError(400, "A valid email address is required");
  }

  const existing = await db.users.findByEmail(input.email);
  if (existing) {
    throw new HttpError(409, "That person is already a member of this workspace");
  }

  const user = await db.users.create({
    email: input.email,
    name: input.name,
    workspaceId,
    role: "member",
  });

  await sendInviteEmail(user.email, workspaceId);
  return { id: user.id };
}
