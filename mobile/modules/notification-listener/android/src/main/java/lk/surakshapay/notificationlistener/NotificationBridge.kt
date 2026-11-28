package lk.surakshapay.notificationlistener

/**
 * Hands messages from the listener service to the module, which forwards them to JavaScript.
 *
 * The service and the module have separate lifecycles, so they meet here. When JavaScript is not
 * listening (app closed), messages are dropped for now. Checking them while the app is closed is
 * the next step (a headless task or a native filter), not part of this scaffold.
 */
object NotificationBridge {
  @Volatile
  private var listener: ((Map<String, Any?>) -> Unit)? = null

  fun setListener(newListener: ((Map<String, Any?>) -> Unit)?) {
    listener = newListener
  }

  fun emit(payload: Map<String, Any?>) {
    listener?.invoke(payload)
  }
}
