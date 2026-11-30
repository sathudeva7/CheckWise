package lk.surakshapay.notificationlistener

/**
 * What happens to one message after the contact check (spec 005, contracts §1).
 *
 * The message's text and sender exist only inside `startTask`, so for a saved contact, and
 * without the contact permission, they are never handed on. A skip is counted with no details.
 */
object MessageGate {
  fun handle(decision: Decision, startTask: () -> Unit, countSkip: () -> Unit) {
    when (decision) {
      Decision.NOT_ALLOWED -> Unit
      Decision.SAVED_CONTACT -> countSkip()
      Decision.UNKNOWN -> startTask()
    }
  }
}
