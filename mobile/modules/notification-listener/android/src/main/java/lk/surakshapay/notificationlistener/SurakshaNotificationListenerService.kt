package lk.surakshapay.notificationlistener

import android.app.Notification
import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.os.Bundle
import android.os.Parcelable
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log

/**
 * Receives every notification Android posts, after the user turns on Notification access.
 *
 * Only apps the user chose to watch are passed on (see [WatchedApps]). Nothing is stored here:
 * each message is handed to the JavaScript task `SurakshaIncoming` ([IncomingMessageTaskService]),
 * which runs the on-device filter, the check and the alert, also while the app is closed
 * (spec 003). Messages from other apps are dropped immediately.
 *
 * While Android keeps this listener bound, it also watches the network: when a connection comes
 * back, it starts the task with `kind = "retry"`, so messages that could not be checked are retried.
 */
class SurakshaNotificationListenerService : NotificationListenerService() {

  private var networkCallback: ConnectivityManager.NetworkCallback? = null

  override fun onListenerConnected() {
    val connectivity = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
    val callback = object : ConnectivityManager.NetworkCallback() {
      override fun onAvailable(network: Network) {
        IncomingMessageTaskService.start(
          this@SurakshaNotificationListenerService,
          Bundle().apply { putString("kind", "retry") }
        )
      }
    }
    try {
      connectivity.registerDefaultNetworkCallback(callback)
      networkCallback = callback
    } catch (e: RuntimeException) {
      Log.w(TAG, "could not watch the network; retries happen on the next message", e)
    }
  }

  override fun onListenerDisconnected() {
    networkCallback?.let {
      val connectivity = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
      runCatching { connectivity.unregisterNetworkCallback(it) }
    }
    networkCallback = null
  }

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
    // Android 15+ replaces messages that look like one-time codes with this text for listeners.
    val hidden = message.text.contains(HIDDEN_TEXT, ignoreCase = true)
    IncomingMessageTaskService.start(
      this,
      Bundle().apply {
        putString("kind", "message")
        putString("key", sbn.key)
        putString("packageName", sbn.packageName)
        putString("sender", if (hidden) null else message.sender)
        putString("conversation", if (hidden) null else message.conversation)
        putString("text", if (hidden) null else message.text)
        putDouble("postedAt", sbn.postTime.toDouble())
        putBoolean("hidden", hidden)
      }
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
    private const val HIDDEN_TEXT = "Sensitive notification content hidden"
  }
}
