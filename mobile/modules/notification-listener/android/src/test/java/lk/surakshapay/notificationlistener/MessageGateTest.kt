package lk.surakshapay.notificationlistener

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * Spec 005 SC-004: for a saved contact, or without the contact permission, the background task
 * is never started, so the message's text and sender go nowhere.
 */
class MessageGateTest {

  private fun run(decision: Decision): Pair<Int, Int> {
    var started = 0
    var counted = 0
    MessageGate.handle(decision, startTask = { started++ }, countSkip = { counted++ })
    return started to counted
  }

  @Test fun notAllowedDoesNothing() = assertEquals(0 to 0, run(Decision.NOT_ALLOWED))

  @Test fun savedContactOnlyCountsTheSkip() = assertEquals(0 to 1, run(Decision.SAVED_CONTACT))

  @Test fun unknownOnlyStartsTheTask() = assertEquals(1 to 0, run(Decision.UNKNOWN))
}
