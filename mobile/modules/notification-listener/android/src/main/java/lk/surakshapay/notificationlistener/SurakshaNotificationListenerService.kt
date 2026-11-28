package lk.surakshapay.notificationlistener

import android.app.Notification
import android.os.Bundle
import android.os.Parcelable
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log

/**
 * Receives every notification Android posts, after the user turns on Notification access.
 *
 * Only apps the user chose to watch are passed on (see [WatchedApps]). Nothing is stored here:
 * the message goes to the JavaScript side in memory, where the on-device filter decides whether
 * it needs a check. Messages from other apps are dropped immediately.
 */
class SurakshaNotificationListenerService : NotificationListenerService() {

  override fun onNotificationPosted(sbn: StatusBarNotification) {
    if (sbn.packageName == packageName) return // our own alerts
    if (!WatchedApps.contains(this, sbn.packageName)) return

    val notification = sbn.notification ?: return
    // A group summary repeats the messages of its children ("3 new messages"); skip it.
    if (notification.flags and Notification.FLAG_GROUP_SUMMARY != 0) return
    // Status notifications such as "Messages is doing work in the background" are not messages.
    if (sbn.isOngoing || notification.flags and Notification.FLAG_FOREGROUND_SERVICE != 0) return
    if (notification.category == Notification.CATEGORY_SERVICE ||
      notification.category == Notification.CATEGORY_PROGRESS) return

    val message = extractMessage(notification.extras) ?: return
    NotificationBridge.emit(
      mapOf(
        "key" to sbn.key,
        "packageName" to sbn.packageName,
        "sender" to message.sender,
        "text" to message.text,
        "conversation" to message.conversation,
        "postedAt" to sbn.postTime.toDouble(),
      )
    )
  }

  private data class ExtractedMessage(val sender: String?, val text: String, val conversation: String?)

  /**
   * Chat apps (Messages, WhatsApp) use MessagingStyle: the newest message is the last entry of
   * EXTRA_MESSAGES. Other apps put the text in EXTRA_BIG_TEXT or EXTRA_TEXT.
   */
  private fun extractMessage(extras: Bundle?): ExtractedMessage? {
    if (extras == null) return null
    val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()
    val conversation = extras.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE)?.toString()

    @Suppress("DEPRECATION")
    val messages: Array<Parcelable>? = extras.getParcelableArray(Notification.EXTRA_MESSAGES)
    val latest = messages?.lastOrNull() as? Bundle
    if (latest != null) {
      val text = latest.getCharSequence("text")?.toString()
      if (!text.isNullOrBlank()) {
        val sender = senderName(latest) ?: title
        return ExtractedMessage(sender, text, conversation)
      }
    }

    val text = (extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
      ?: extras.getCharSequence(Notification.EXTRA_TEXT))?.toString()
    if (text.isNullOrBlank()) {
      Log.d(TAG, "notification without text skipped")
      return null
    }
    return ExtractedMessage(title, text, conversation)
  }

  private fun senderName(message: Bundle): String? {
    @Suppress("DEPRECATION")
    val person = message.getParcelable<android.app.Person>("sender_person")
    return person?.name?.toString() ?: message.getCharSequence("sender")?.toString()
  }

  companion object {
    private const val TAG = "SurakshaListener"
  }
}
