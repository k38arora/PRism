import { db } from "../db";
import { emailChannel } from "./emailChannel";
import { smsChannel } from "./smsChannel";
import type { Notification } from "./types";

export async function sendNotification(
  userId: string,
  notification: Notification,
): Promise<void> {
  const user = await db.users.findById(userId);
  if (!user) {
    return;
  }

  const prefs = await db.notificationPrefs.findForUser(userId);

  if (!prefs.emailOptOut) {
    await emailChannel.send(user.email, notification);
  }

  if (user.phoneNumber) {
    await smsChannel.send(user.phoneNumber, notification);
  }
}
