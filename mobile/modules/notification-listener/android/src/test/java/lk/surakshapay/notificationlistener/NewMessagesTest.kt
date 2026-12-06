package lk.surakshapay.notificationlistener

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * Tester report, 1 Dec: several messages sent at once in one chat were counted as one. Android
 * can post one notification for all of them, so every message not yet handed on must be taken.
 */
class NewMessagesTest {

  private data class Msg(val text: String, val time: Long)

  private val minute = 60_000L
  private val now = 1_000 * minute
  private val seen = NewMessages(recentMs = 15 * minute)
  private fun take(key: String, vararg messages: Msg, postedAt: Long = now) =
    seen.take(key, messages.toList(), postedAt) { it.time }.map { it.text }

  @Test fun firstNotificationGivesTheMessagesThatJustArrived() =
    assertEquals(
      listOf("b", "c", "d"),
      take("k", Msg("a", now - 60 * minute), Msg("b", now - 2000), Msg("c", now - 1000), Msg("d", now))
    )

  @Test fun firstNotificationDoesNotGoBackToOldUnreadMessages() =
    // They may be from before the app was set up.
    assertEquals(listOf("c"), take("k", Msg("a", now - 600 * minute), Msg("b", now - 16 * minute), Msg("c", now)))

  @Test fun everyMessageSinceTheLastOneIsTaken() {
    take("k", Msg("a", now))
    assertEquals(
      listOf("b", "c", "d"),
      take("k", Msg("a", now), Msg("b", now + 1), Msg("c", now + 2), Msg("d", now + 3), postedAt = now + 5)
    )
  }

  @Test fun theSameNotificationPostedAgainGivesItsNewestMessage() {
    // JavaScript drops it as a duplicate (same key, text and time).
    take("k", Msg("a", now - 1), Msg("b", now))
    assertEquals(listOf("b"), take("k", Msg("a", now - 1), Msg("b", now)))
  }

  @Test fun aLateDeliveryStillGivesItsNewestMessage() =
    // The phone was offline: every message is older than "just arrived".
    assertEquals(listOf("b"), take("k", Msg("a", now - 90 * minute), Msg("b", now - 80 * minute)))

  @Test fun conversationsAreKeptApart() {
    take("k1", Msg("a", now))
    assertEquals(listOf("w", "x"), take("k2", Msg("w", now - 2), Msg("x", now - 1)))
  }

  @Test fun withoutTimesOnlyTheNewestMessageIsTaken() {
    take("k", Msg("a", 0))
    assertEquals(listOf("b"), take("k", Msg("a", 0), Msg("b", 0)))
  }

  @Test fun noMessagesGivesNothing() = assertEquals(emptyList<String>(), take("k"))

  @Test fun onlyTheMostRecentConversationsAreRemembered() {
    val small = NewMessages(max = 2, recentMs = 15 * minute)
    val time = { m: Msg -> m.time }
    val old = Msg("old", now - 60 * minute)
    for (key in listOf("k1", "k2", "k3")) small.take(key, listOf(old), now, time)
    val next = listOf(old, Msg("b", now - 30 * minute), Msg("c", now - 20 * minute))
    // k1 was forgotten, so it is a first notification again: only its newest message.
    assertEquals(listOf(next[2]), small.take("k1", next, now, time))
    // k3 is remembered: everything after "old".
    assertEquals(listOf(next[1], next[2]), small.take("k3", next, now, time))
  }
}
