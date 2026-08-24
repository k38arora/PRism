export interface NotificationPrefs {
  userId: string;
  /** Suppresses all email notifications. Set from the unsubscribe link. */
  emailOptOut: boolean;
  /** Suppresses all SMS notifications. Set by replying STOP, or in settings. */
  smsOptOut: boolean;
  updatedAt: Date;
}
