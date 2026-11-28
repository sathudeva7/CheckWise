/** One message read from a watched app's notification. Held in memory only. */
export type CapturedNotification = {
  /** Android's key for the notification; the same conversation can post several times. */
  key: string;
  /** App that posted it, e.g. com.google.android.apps.messaging or com.whatsapp. */
  packageName: string;
  /** Sender name or number, when the notification shows one. */
  sender: string | null;
  /** Newest message text in the notification. */
  text: string;
  /** Group or conversation title for chat apps, when there is one. */
  conversation: string | null;
  /** When Android posted it, in milliseconds since 1970. */
  postedAt: number;
};

export type NotificationListenerEvents = {
  onNotification: (event: CapturedNotification) => void;
};
