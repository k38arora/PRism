import { createHash, randomBytes } from "crypto";

import { db } from "../db";
import { sendEmail } from "../email/sendEmail";
import { HttpError } from "../http/errors";

const PENDING_TTL_MS = 24 * 60 * 60 * 1000;

export async function requestEmailChange(userId: string, newEmail: string): Promise<void> {
  const user = await db.users.findById(userId);
  if (!user) {
    throw new HttpError(404, "Account not found");
  }

  const taken = await db.users.findByEmail(newEmail);
  if (taken) {
    throw new HttpError(409, "That email address is already in use");
  }

  const raw = randomBytes(32).toString("hex");

  await db.pendingEmailChanges.create({
    userId: user.id,
    newEmail,
    tokenHash: createHash("sha256").update(raw).digest("hex"),
    expiresAt: new Date(Date.now() + PENDING_TTL_MS),
    confirmedAt: null,
  });

  await sendEmail(newEmail, "Confirm your new email address", confirmLink(raw));
  await sendEmail(
    user.email,
    "Someone requested an email change on your account",
    `A change to ${newEmail} was requested. If this wasn't you, contact support.`,
  );
}

export async function confirmEmailChange(raw: string): Promise<void> {
  const tokenHash = createHash("sha256").update(raw).digest("hex");
  const pending = await db.pendingEmailChanges.findByHash(tokenHash);

  if (!pending || pending.confirmedAt !== null || pending.expiresAt < new Date()) {
    throw new HttpError(400, "This confirmation link is no longer valid");
  }

  const taken = await db.users.findByEmail(pending.newEmail);
  if (taken) {
    throw new HttpError(409, "That email address is already in use");
  }

  await db.transaction(async (tx) => {
    await tx.users.updateEmail(pending.userId, pending.newEmail);
    await tx.pendingEmailChanges.markConfirmed(pending.id);
  });
}

function confirmLink(raw: string): string {
  return `${process.env.APP_URL}/account/email/confirm?token=${raw}`;
}
