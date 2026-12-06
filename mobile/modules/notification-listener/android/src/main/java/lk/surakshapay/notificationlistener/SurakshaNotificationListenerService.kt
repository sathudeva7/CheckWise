package lk.surakshapay.notificationlistener

import android.app.Notification
import android.app.Person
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
 * Only apps the user chose to watch are passed on (see [WatchedApps]), and only messages whose
 * sender is not a saved contact (see [ContactCheck], spec 005): a contact's message is dropped
 * here and never reaches JavaScript. Without the contact permission every message is dropped.
 * No message is stored here: each remaining message is handed to the JavaScript task
 * `SurakshaIncoming` ([IncomingMessageTaskService]), which runs the on-device filter, the check
 * and the alert, also while the app is closed (spec 003). Only the time of the newest message
 * handed on is remembered per conversation, in memory ([NewMessages]), so that messages which
 * arrive together are all taken.
 *
 * While Android keeps this listener bound, it also watches the network: when a connection comes
 * back, it starts the task with `kind = "retry"`, so messages that could not be checked are retried.
 */
class SurakshaNotificationListenerService : NotificationListenerService() {

  private var networkCallback: ConnectivityManager.NetworkCallback? = null
  private val newMessages = NewMessages()

  override fun onListenerConnected() {
    val connectivity = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
    val callback = object : ConnectivityManager.NetworkCallback() {
      override fun onAvailable(network: Network) {
        // Without the contact lookup nothing is checked automatically, retries included (spec 005).
        if (!ContactCheck.allowed(this@SurakshaNotificationListenerService)) return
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

    val listed = extractMessages(notification.extras)
    // Messages that arrive together can share one notification: take each one not yet handed on.
    for (message in newMessages.take(sbn.key, listed, sbn.postTime) { it.time }) {
      // A saved contact's message stops here: the task below is never started for it (spec 005).
      val decision = ContactCheck.decide(
        ContactCheck.allowed(this),
        AndroidContactLookup(this),
        sbn.packageName,
        message.sender,
        message.senderLink
      )
      MessageGate.handle(
        decision,
        startTask = { startTask(sbn, message) },
        countSkip = { ContactSkips.add(this) }
      )
    }
  }

  private fun startTask(sbn: StatusBarNotification, message: ExtractedMessage) {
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
        putDouble("messageTime", message.time.toDouble())
        putBoolean("hidden", hidden)
      }
    )
  }

  /**
   * `senderLink` is the sender's contact link when the app attached one; used only to decide.
   * `time` is when the message was sent, as the chat app reports it; 0 when it gives none.
   */
  private data class ExtractedMessage(
    val sender: String?,
    val text: String,
    val conversation: String?,
    val senderLink: String?,
    val time: Long,
  )

  /**
   * Chat apps (Messages, WhatsApp) use MessagingStyle: EXTRA_MESSAGES lists the conversation's
   * unread messages, oldest first. Other apps put one text in EXTRA_BIG_TEXT or EXTRA_TEXT.
   */
  private fun extractMessages(extras: Bundle?): List<ExtractedMessage> {
    if (extras == null) return emptyList()
    val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()
    val conversation = extras.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE)?.toString()

    @Suppress("DEPRECATION")
    val bundles = extras.getParcelableArray(Notification.EXTRA_MESSAGES).orEmpty().mapNotNull { it as? Bundle }
    val newest = bundles.lastOrNull()
    if (!newest?.getCharSequence("text").isNullOrBlank()) {
      return bundles.mapNotNull { message ->
        val text = message.getCharSequence("text")?.toString()
        if (text.isNullOrBlank()) return@mapNotNull null
        val person = senderPerson(message)
        val sender = person?.name?.toString() ?: message.getCharSequence("sender")?.toString() ?: title
        ExtractedMessage(sender, text, conversation, person?.uri ?: onlyPersonLink(extras), message.getLong("time"))
      }
    }

    // No list, or the newest message has no text (a photo): the notification's own text is used.
    val text = (extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
      ?: extras.getCharSequence(Notification.EXTRA_TEXT))?.toString()
    if (text.isNullOrBlank()) {
      Log.d(TAG, "notification without text skipped")
      return emptyList()
    }
    val time = newest?.getLong("time") ?: 0
    return listOf(ExtractedMessage(title, text, conversation, onlyPersonLink(extras), time))
  }

  @Suppress("DEPRECATION")
  private fun senderPerson(message: Bundle): Person? = message.getParcelable("sender_person")

  /**
   * Messaging apps list the people of a conversation on the notification. In a one-to-one chat
   * that is the sender; in a group it is not, so a group's list is never used.
   */
  private fun onlyPersonLink(extras: Bundle): String? {
    if (extras.getBoolean(Notification.EXTRA_IS_GROUP_CONVERSATION, false)) return null
    @Suppress("DEPRECATION")
    val people: ArrayList<Person>? = extras.getParcelableArrayList(Notification.EXTRA_PEOPLE_LIST)
    return people?.singleOrNull()?.uri
  }

  companion object {
    private const val TAG = "SurakshaListener"
    private const val HIDDEN_TEXT = "Sensitive notification content hidden"
  }
}
