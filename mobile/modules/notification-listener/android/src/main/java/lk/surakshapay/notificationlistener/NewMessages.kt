package lk.surakshapay.notificationlistener

/**
 * Picks the messages of a notification that have not been handed on yet.
 *
 * A chat app lists a conversation's unread messages on one notification and posts it again for
 * each new message. When several arrive at once Android may deliver only the last of those
 * posts, so taking just the newest message loses the others. This remembers, per notification
 * key, the time of the newest message already handed on, and returns everything after it.
 *
 * Only the key and that time are kept, in memory, for the most recent conversations: never a
 * message's text or sender. A conversation seen for the first time gives its newest message and
 * the ones sent shortly before it ([recentMs]); older unread messages are not gone back to.
 * Handing a message on twice is harmless: JavaScript drops the copy (same key, text and time).
 */
class NewMessages(private val max: Int = 200, private val recentMs: Long = 15 * 60 * 1000L) {

  private val newest = object : LinkedHashMap<String, Long>(16, 0.75f, true) {
    override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Long>) = size > max
  }

  /**
   * `messages` oldest first, as the notification lists them; `timeOf` is 0 when unknown;
   * `postedAt` is when Android posted the notification.
   */
  @Synchronized
  fun <T> take(key: String, messages: List<T>, postedAt: Long, timeOf: (T) -> Long): List<T> {
    val last = messages.lastOrNull() ?: return emptyList()
    val before = newest[key]
    val lastTime = timeOf(last)
    if (lastTime > 0) newest[key] = maxOf(lastTime, before ?: 0)
    val after = before ?: (postedAt - recentMs)
    val fresh = messages.filter { timeOf(it) > after }
    // Nothing newer (the same notification again, or no times): its newest message goes on as
    // before, and JavaScript drops it if it is a copy.
    return fresh.ifEmpty { listOf(last) }
  }
}
